"""JAKA ``jkrc`` robot — connect/login/logout, TCP pose, joint_move aligned with rceshi + hardware_service."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from welding_app.config import SDK_ROOT

from ..base import RobotBackend
from ..exceptions import HardwareError, NotConnectedError
from ..native_env import prepend_bundle_search_path
from ..types import Pose6


def jaka_bundle_dir() -> Path:
    return SDK_ROOT / "robots" / "jaka"


class RceshiJakaRobotBackend(RobotBackend):
    """Same usage as ``3d_reconstruction/recon_gui/core/hardware_service.connect_robot`` / ``robot_module``."""

    key = "rceshi_jaka"
    label = "节卡 JAKA（jkrc，与 3d_reconstruction/rceshi 同款资源布局）"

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

    def get_tcp_pose(self) -> Pose6:
        """TCP from ``get_actual_tcp_position()``：位置 mm，姿态与 SDK 一致（通常为弧度）。"""
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")
        ret = self._robot.get_actual_tcp_position()
        if not isinstance(ret, (list, tuple)) or len(ret) < 2 or ret[0] != 0:
            raise HardwareError(f"读取 TCP 失败: {ret}")
        tcp = ret[1]
        if len(tcp) != 6:
            raise HardwareError(f"TCP 长度异常: {len(tcp)}")
        return Pose6(
            float(tcp[0]),
            float(tcp[1]),
            float(tcp[2]),
            float(tcp[3]),
            float(tcp[4]),
            float(tcp[5]),
        )

    def move_joint_positions(self, radians: Sequence[float]) -> None:
        """``joint_move(joint_move_radians, 0, False, speed)``，与 robot_module 一致。"""
        if self._robot is None:
            raise NotConnectedError("rceshi_jaka 未连接")
        joint_list = [float(x) for x in radians]
        if len(joint_list) != 6:
            raise HardwareError(f"需要 6 个关节角（弧度），收到 {len(joint_list)} 个")
        ret = self._robot.joint_move(joint_list, 0, False, self._joint_speed_rad_s)
        if not isinstance(ret, (list, tuple)) or len(ret) == 0 or ret[0] != 0:
            raise HardwareError(f"关节运动失败: {ret}")
