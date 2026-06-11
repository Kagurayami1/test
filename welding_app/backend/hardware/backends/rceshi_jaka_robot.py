"""JAKA ``jkrc`` robot — connect/login/logout, TCP pose, joint_move aligned with rceshi + hardware_service."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from welding_app.config import REAL_ROBOT_JOINT_COMMAND_LIMITS_DEG, SDK_ROOT

from ..base import RobotBackend
from ..exceptions import HardwareError, NotConnectedError
from ..native_env import prepend_bundle_search_path
from ..types import Pose6


def jaka_bundle_dir() -> Path:
    return SDK_ROOT / "robots" / "jaka"


def _jkrc_joint_payload_to_six(payload: object, *, depth: int = 0) -> tuple[float, ...] | None:
    """解析 jkrc 关节数组。

    - 常见：6 个 float（关节 1..6），或 7 个（索引 0 占位，1..6 为关节）。
    - 部分版本 ``get_actual_joint_position`` 的 ``ret[1]`` 实为 ``get_robot_status`` 的
      24 元组，关节角在索引 **19**（官方文档「robotstatus return data order」）。
    """
    if payload is None or depth > 3:
        return None
    if isinstance(payload, (list, tuple)) and len(payload) in (24, 25):
        try:
            return _jkrc_joint_payload_to_six(payload[19], depth=depth + 1)
        except (IndexError, TypeError, ValueError):
            return None
    try:
        arr = np.asarray(payload, dtype=np.float64).ravel()
    except (TypeError, ValueError):
        return None
    n = int(arr.size)
    if n >= 7:
        return tuple(float(arr[i]) for i in range(1, 7))
    if n == 6:
        return tuple(float(arr[i]) for i in range(6))
    return None


def _jkrc_robot_status_explain(st: object) -> str:
    """节卡 V3 ``get_robot_status`` 的 ``ret[1]``：索引 2=上电、3=使能；长度常为 25（文档曾写 24）。"""
    if not isinstance(st, (list, tuple)) or len(st) < 4:
        return ""
    try:
        inpos = st[1]
        powered = st[2]
        enabled = st[3]
    except (IndexError, TypeError):
        return ""
    parts = [
        f"robotstatus: len={len(st)}",
        f"inpos={inpos!r}",
        f"powered_on={powered!r}(需1)",
        f"enabled={enabled!r}(需1)",
    ]
    try:
        pi = int(powered)
        ei = int(enabled)
    except (TypeError, ValueError):
        pi, ei = 0, 0
    if pi != 1 or ei != 1:
        parts.append(
            "→ 未上电或未使能时伺服反馈关节角常为全0；请在示教器「上电+使能」，"
            "或在连接后调用 jkrc 的 power_on()/enable_robot()（注意安全）"
        )
    if len(st) > 19:
        try:
            parts.append(f"joint_pos[19]={_jkrc_repr_short(st[19], 100)}")
        except Exception as exc:  # noqa: BLE001
            parts.append(f"joint_pos[19]_err={exc!r}")
    return " | ".join(parts)


def _jkrc_describe_joint_ret(method: str, ret: object) -> str:
    """供界面日志排查：截断的原始返回结构说明。"""
    parts: list[str] = [method]
    if ret is None:
        return f"{method}: ret=None"
    try:
        parts.append(f"ret0={ret[0]!r}")
        body = ret[1]
        parts.append(f"ret1_type={type(body).__name__}")
        if isinstance(body, (list, tuple)):
            parts.append(f"ret1_len={len(body)}")
            if method == "get_robot_status" and len(body) >= 4:
                parts.append(_jkrc_robot_status_explain(body))
            if len(body) >= 24:
                try:
                    jp = body[19]
                    parts.append(f"ret1[19]_type={type(jp).__name__}")
                    parts.append(f"ret1[19]_preview={_jkrc_repr_short(jp)}")
                except Exception as exc:  # noqa: BLE001
                    parts.append(f"ret1[19]_err={exc!r}")
            elif len(body) < 24:
                parts.append(f"ret1_preview={_jkrc_repr_short(body)}")
        else:
            parts.append(f"ret1_preview={_jkrc_repr_short(body)}")
    except Exception as exc:  # noqa: BLE001
        parts.append(f"read_err={exc!r}")
    return " | ".join(parts)


def _jkrc_repr_short(obj: object, limit: int = 160) -> str:
    try:
        s = repr(obj)
    except Exception as exc:  # noqa: BLE001
        return f"<repr_err {exc!r}>"
    return s if len(s) <= limit else s[: limit - 3] + "..."


def _jkrc_rad_or_deg_to_rad(vals: tuple[float, ...]) -> tuple[float, ...]:
    """若数值明显超出 ±2π，按度转弧度（兼容部分固件/封装）。"""
    if not vals:
        return vals
    m = max(abs(v) for v in vals)
    if m > 2.0 * math.pi + 0.01:
        return tuple(math.radians(v) for v in vals)
    return vals


class RceshiJakaRobotBackend(RobotBackend):
    """Same usage as ``3d_reconstruction/recon_gui/core/hardware_service.connect_robot`` / ``robot_module``."""

    key = "rceshi_jaka"
    label = "节卡 JAKA 机器人"

    def __init__(
        self,
        *,
        ip: str = "192.168.1.10",
        joint_speed_rad_s: float = 2.4,
        **kwargs: Any,
    ) -> None:
        _ = kwargs
        self._ip = ip
        self._joint_speed_rad_s = float(joint_speed_rad_s)
        self._robot: Any = None
        self.last_joint_sdk_trace: str = ""
        self.last_motion_command_trace: str = ""

    def connect(self) -> None:
        bundle = jaka_bundle_dir()
        pyd = bundle / "jkrc.pyd"
        if not pyd.is_file():
            raise HardwareError(
                "未找到 jkrc.pyd。请从厂商包或 "
                "`3d_reconstruction/rceshi/sdk/` 复制到 "
                f"{pyd.parent} 后再试。"
            )
        prepend_bundle_search_path(bundle)
        try:
            import jkrc  # type: ignore[import-not-found]
        except Exception as exc:  # noqa: BLE001
            raise HardwareError(f"导入 jkrc 失败: {exc}") from exc

        robot = jkrc.RC(self._ip)
        ret = robot.login()
        if not isinstance(ret, (list, tuple)) or len(ret) == 0 or ret[0] != 0:
            raise HardwareError(f"机器人登录失败: {ret}")
        self._robot = robot

    def disconnect(self) -> None:
        if self._robot is None:
            return
        try:
            self._robot.logout()
        finally:
            self._robot = None

    def is_connected(self) -> bool:
        return self._robot is not None

    def status_fields(self) -> Mapping[str, Any]:
        fields: dict[str, Any] = {"connected": self.is_connected(), "ip": self._ip}
        if self._robot is None:
            return fields
        fn = getattr(self._robot, "get_robot_status", None)
        if not callable(fn):
            return fields
        try:
            ret = fn()
        except Exception as exc:  # noqa: BLE001
            fields["status_error"] = str(exc)
            return fields
        if isinstance(ret, (list, tuple)) and len(ret) >= 2 and ret[0] == 0:
            body = ret[1]
            if isinstance(body, (list, tuple)) and len(body) >= 4:
                fields["in_position"] = bool(body[1])
                fields["powered"] = bool(body[2])
                fields["enabled"] = bool(body[3])
        return fields

    def get_tcp_pose(self) -> Pose6:
        """TCP from ``get_actual_tcp_position()``：位置 mm；姿态 Rx,Ry,Rz 与 SDK 一致（多为弧度，过大时按度解析）。"""
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")
        ret = self._robot.get_actual_tcp_position()
        if not isinstance(ret, (list, tuple)) or len(ret) < 2 or ret[0] != 0:
            raise HardwareError(f"读取 TCP 失败: {ret}")
        tcp = ret[1]
        if len(tcp) != 6:
            raise HardwareError(f"TCP 长度异常: {len(tcp)}")
        rx, ry, rz = _jkrc_rad_or_deg_to_rad((float(tcp[3]), float(tcp[4]), float(tcp[5])))
        return Pose6(
            float(tcp[0]),
            float(tcp[1]),
            float(tcp[2]),
            rx,
            ry,
            rz,
        )

    def get_joint_positions_radians(self) -> Sequence[float] | None:
        """读取当前关节角（弧度）。

        依次尝试 ``get_actual_joint_position``、``get_joint_position``、``get_robot_status``
        中索引 19 的 ``joint_position``；并兼容 ``ret[1]`` 为 24 元组整表的情况。
        """
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")

        dbg: list[str] = []

        def _invoke(method: str) -> object | None:
            fn = getattr(self._robot, method, None)
            if not callable(fn):
                dbg.append(f"{method}: <无此方法>")
                return None
            try:
                ret = fn()
            except Exception as exc:  # noqa: BLE001
                dbg.append(f"{method}: 调用异常 {exc!r}")
                return None
            dbg.append(_jkrc_describe_joint_ret(method, ret))
            if not isinstance(ret, (list, tuple)) or len(ret) < 2:
                return None
            return ret

        def _six_from_ret(ret: object | None) -> tuple[float, ...] | None:
            if ret is None or not isinstance(ret, (list, tuple)) or len(ret) < 2 or ret[0] != 0:
                return None
            return _jkrc_joint_payload_to_six(ret[1])

        actual_ret = _invoke("get_actual_joint_position")
        cmd_ret = _invoke("get_joint_position")

        status_ret: object | None = None
        st_fn = getattr(self._robot, "get_robot_status", None)
        if callable(st_fn):
            try:
                status_ret = st_fn()
                dbg.append(_jkrc_describe_joint_ret("get_robot_status", status_ret))
            except Exception as exc:  # noqa: BLE001
                dbg.append(f"get_robot_status: 调用异常 {exc!r}")

        actual = _six_from_ret(actual_ret)
        cmd = _six_from_ret(cmd_ret)
        status_joints: tuple[float, ...] | None = None
        if isinstance(status_ret, (list, tuple)) and len(status_ret) >= 2 and status_ret[0] == 0:
            body = status_ret[1]
            if isinstance(body, (list, tuple)) and len(body) > 19:
                try:
                    status_joints = _jkrc_joint_payload_to_six(body[19])
                except (IndexError, TypeError, ValueError):
                    status_joints = None

        def _is_nonzero(t: tuple[float, ...] | None) -> bool:
            return t is not None and any(abs(x) > 1e-9 for x in t)

        chosen: tuple[float, ...] | None
        if _is_nonzero(actual):
            chosen = actual
        elif _is_nonzero(cmd):
            chosen = cmd
        elif _is_nonzero(status_joints):
            chosen = status_joints
        else:
            chosen = actual if actual is not None else (cmd if cmd is not None else status_joints)

        self.last_joint_sdk_trace = " || ".join(dbg)
        if chosen is None:
            return None
        return _jkrc_rad_or_deg_to_rad(chosen)

    def joint_command_limits_radians(self) -> Sequence[tuple[float, float]] | None:
        return tuple(
            (math.radians(float(lo)), math.radians(float(hi)))
            for lo, hi in REAL_ROBOT_JOINT_COMMAND_LIMITS_DEG
        )

    def move_joint_positions(self, radians: Sequence[float]) -> None:
        """``joint_move(joint_move_radians, 0, False, speed)``，与 robot_module 一致。"""
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")
        joint_list = [float(x) for x in radians]
        if len(joint_list) != 6:
            raise HardwareError(f"需要 6 个关节角（弧度），收到 {len(joint_list)} 个")
        before = self.get_joint_positions_radians()
        ret = self._robot.joint_move(joint_list, 0, False, self._joint_speed_rad_s)
        self.last_motion_command_trace = self._format_joint_move_trace(
            target=joint_list,
            current=before,
            ret=ret,
        )
        if not isinstance(ret, (list, tuple)) or len(ret) == 0 or ret[0] != 0:
            raise HardwareError(f"关节运动失败: {ret}")

    def _format_joint_move_trace(
        self,
        *,
        target: Sequence[float],
        current: Sequence[float] | None,
        ret: object,
    ) -> str:
        target_arr = np.asarray(tuple(float(x) for x in target), dtype=np.float64)
        target_deg = np.degrees(target_arr)
        if current is None:
            return (
                "joint_move: current=<unavailable>, "
                f"target_deg={np.array2string(target_deg, precision=3)}, "
                f"speed_rad_s={self._joint_speed_rad_s:.3f}, ret={ret!r}"
            )
        current_arr = np.asarray(tuple(float(x) for x in current), dtype=np.float64)
        n = min(current_arr.size, target_arr.size)
        max_delta_deg = (
            float(np.degrees(np.max(np.abs(target_arr[:n] - current_arr[:n]))))
            if n > 0
            else 0.0
        )
        return (
            f"joint_move: current_deg={np.array2string(np.degrees(current_arr[:n]), precision=3)}, "
            f"target_deg={np.array2string(target_deg[:n], precision=3)}, "
            f"max_delta_deg={max_delta_deg:.3f}, "
            f"speed_rad_s={self._joint_speed_rad_s:.3f}, ret={ret!r}"
        )

    def emergency_stop(self) -> None:
        """Abort the current motion command with the fastest SDK call available."""
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")
        attempts = (
            ("motion_abort", ()),
            ("jog_stop", (-1,)),
            ("program_abort", ()),
        )
        missing: list[str] = []
        last_ret: object | None = None
        for method, args in attempts:
            fn = getattr(self._robot, method, None)
            if not callable(fn):
                missing.append(method)
                continue
            ret = fn(*args)
            last_ret = ret
            if isinstance(ret, (list, tuple)) and len(ret) > 0 and ret[0] == 0:
                return
            raise HardwareError(f"机器人运动中断失败（{method}）: {ret}")
        raise HardwareError(
            "当前 jkrc SDK 未提供运动中断接口；尝试过 "
            f"{', '.join(missing)}，最后返回 {last_ret!r}"
        )

    def move_tcp_pose_mm_deg(
        self,
        pose_mm_deg: Sequence[float],
        *,
        speed_mm_s: float | None = None,
    ) -> None:
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")
        pose = [float(x) for x in pose_mm_deg]
        if len(pose) != 6:
            raise HardwareError(f"TCP 位姿需要 6 个值，收到 {len(pose)} 个")
        pose_sdk = [
            pose[0],
            pose[1],
            pose[2],
            math.radians(pose[3]),
            math.radians(pose[4]),
            math.radians(pose[5]),
        ]
        speed = float(speed_mm_s if speed_mm_s is not None else 50.0)
        attempts = (
            ("linear_move", (pose_sdk, 0, False, speed)),
            ("linear_move_extend", (pose_sdk, 0, False, speed)),
            ("moveL", (pose_sdk, 0, False, speed)),
            ("cartesian_move", (pose_sdk, 0, False, speed)),
        )
        missing: list[str] = []
        last_ret: object | None = None
        for method, args in attempts:
            fn = getattr(self._robot, method, None)
            if not callable(fn):
                missing.append(method)
                continue
            ret = fn(*args)
            last_ret = ret
            if isinstance(ret, (list, tuple)) and len(ret) > 0 and ret[0] == 0:
                return
            raise HardwareError(f"TCP 位姿运动失败（{method}）: {ret}")
        raise HardwareError(
            "当前 jkrc SDK 未提供 TCP 直线运动接口；尝试过 "
            f"{', '.join(missing)}，最后返回 {last_ret!r}"
        )

    def power_on(self) -> None:
        self._call_robot_zero_ret(("power_on",), "机器人上电")

    def power_off(self) -> None:
        self._call_robot_zero_ret(("power_off",), "机器人下电")

    def enable_robot(self) -> None:
        self._call_robot_zero_ret(("enable_robot",), "机器人使能")

    def disable_robot(self) -> None:
        self._call_robot_zero_ret(("disable_robot",), "机器人下使能")

    def _call_robot_zero_ret(self, names: Sequence[str], label: str) -> None:
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")
        for name in names:
            fn = getattr(self._robot, name, None)
            if callable(fn):
                ret = fn()
                if not isinstance(ret, (list, tuple)) or len(ret) == 0 or ret[0] != 0:
                    raise HardwareError(f"{label}失败: {ret}")
                return
        raise HardwareError(f"当前 jkrc SDK 未提供 {label} 接口: {', '.join(names)}")
