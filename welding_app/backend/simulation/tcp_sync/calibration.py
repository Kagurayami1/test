"""节卡 TCP 与 MuJoCo ``attachment_site`` 的 SE(3) 左乘标定。

用「同一姿态」下：实机报告的 TCP（mm + RxRyRz 弧度）与实机六轴（弧度）在仿真里 FK 得到的 site 位姿，
求 ``T_cal`` 使 ``T_cal @ T_reported ≈ T_fk``，之后每条 TCP 流用 ``T_target = T_cal @ T_reported`` 做 IK。

可选数据文件（二选一，后者优先）：
- 环境变量 ``QIYU_TCP_CALIB_JSON``：JSON 路径
- ``<ASSET_ROOT>/jaka_A5/tcp_calib.json``
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Sequence

import mujoco
import numpy as np

from welding_app.backend.simulation.tcp_sync.site_ik import jaka_tcp_rpy_rad_to_rotmat, jaka_tcp_vendor_axes_fix_mm_rad
from welding_app.config import ASSET_ROOT

_calib_path_mtime: tuple[str, float, np.ndarray] | None = None


def _se3(R: np.ndarray, p: np.ndarray) -> np.ndarray:
    T = np.eye(4, dtype=np.float64)
    T[:3, :3] = np.asarray(R, dtype=np.float64).reshape(3, 3)
    T[:3, 3] = np.asarray(p, dtype=np.float64).ravel()[:3]
    return T


def _se3_inv(T: np.ndarray) -> np.ndarray:
    T = np.asarray(T, dtype=np.float64).reshape(4, 4)
    R = T[:3, :3]
    t = T[:3, 3]
    Ti = np.eye(4, dtype=np.float64)
    Ti[:3, :3] = R.T
    Ti[:3, 3] = -R.T @ t
    return Ti


def _site_pose_se3(data: mujoco.MjData, site_id: int) -> np.ndarray:
    p = np.asarray(data.site_xpos[site_id], dtype=np.float64).copy()
    i0 = site_id * 9
    R = np.asarray(data.site_xmat[i0 : i0 + 9], dtype=np.float64).reshape(3, 3).copy()
    return _se3(R, p)


def reported_tcp_to_se3_m(x_mm: float, y_mm: float, z_mm: float, rx_rad: float, ry_rad: float, rz_rad: float) -> np.ndarray:
    x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad = jaka_tcp_vendor_axes_fix_mm_rad(
        x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad
    )
    p = np.array([x_mm, y_mm, z_mm], dtype=np.float64) * 0.001
    R = jaka_tcp_rpy_rad_to_rotmat(rx_rad, ry_rad, rz_rad)
    return _se3(R, p)


def calibration_T_left_from_pair(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    *,
    site_id: int,
    qpos_offset: int,
    num_joints: int,
    joint_rad: Sequence[float],
    x_mm: float,
    y_mm: float,
    z_mm: float,
    rx_rad: float,
    ry_rad: float,
    rz_rad: float,
) -> np.ndarray:
    """由一组「六轴 + TCP」样本计算 ``T_cal = T_fk @ inv(T_reported)``（4×4）。"""
    arr = np.asarray(joint_rad, dtype=np.float64).ravel()
    n = min(int(arr.size), int(num_joints))
    if n < 1:
        raise ValueError("joint_rad 为空")
    off = int(qpos_offset)
    qbak = np.asarray(data.qpos[off : off + int(num_joints)], dtype=np.float64).copy()
    try:
        data.qpos[off : off + n] = arr[:n]
        mujoco.mj_forward(model, data)
        T_fk = _site_pose_se3(data, site_id)
    finally:
        data.qpos[off : off + int(num_joints)] = qbak
        mujoco.mj_forward(model, data)

    T_rep = reported_tcp_to_se3_m(x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad)
    return T_fk @ _se3_inv(T_rep)


def _default_calib_path(model_key: str | None = None) -> Path:
    key = (model_key or os.environ.get("QIYU_SIM_MODEL_KEY", "")).strip()
    if key in ("jaka_A5_rvbust",):
        return ASSET_ROOT / key / "tcp_calib.json"
    return ASSET_ROOT / "jaka_A5" / "tcp_calib.json"


def load_tcp_calib_T_left() -> np.ndarray:
    """返回 4×4 左乘矩阵；无文件或解析失败时为 I。"""
    global _calib_path_mtime
    path_str = os.environ.get("QIYU_TCP_CALIB_JSON", "").strip()
    path = Path(path_str) if path_str else _default_calib_path()
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return np.eye(4, dtype=np.float64)

    if _calib_path_mtime is not None:
        old_p, old_m, old_T = _calib_path_mtime
        if str(path) == old_p and mtime == old_m:
            return old_T

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        T = np.eye(4, dtype=np.float64)
        _calib_path_mtime = (str(path), mtime, T)
        return T

    T = _parse_T_matrix(raw)
    _calib_path_mtime = (str(path), mtime, T)
    return T


def _parse_T_matrix(raw: object) -> np.ndarray:
    if not isinstance(raw, dict):
        return np.eye(4, dtype=np.float64)
    if "T_left" in raw:
        mat = raw["T_left"]
    elif "T" in raw:
        mat = raw["T"]
    else:
        return np.eye(4, dtype=np.float64)
    arr = np.asarray(mat, dtype=np.float64)
    if arr.shape == (4, 4):
        T = arr.copy()
    elif arr.size == 16:
        T = arr.reshape(4, 4).copy()
    else:
        return np.eye(4, dtype=np.float64)
    if not np.isfinite(T).all():
        return np.eye(4, dtype=np.float64)
    R = T[:3, :3]
    if np.linalg.norm(R.T @ R - np.eye(3)) > 0.02:
        return np.eye(4, dtype=np.float64)
    T[3, :] = np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float64)
    return T


def apply_tcp_calib_left(T_left: np.ndarray, x_mm: float, y_mm: float, z_mm: float, rx_rad: float, ry_rad: float, rz_rad: float) -> tuple[np.ndarray, np.ndarray]:
    """``T_target = T_left @ T_reported``，返回 ``(p_target_m, R_target)``。"""
    Tl = np.asarray(T_left, dtype=np.float64).reshape(4, 4)
    Trep = reported_tcp_to_se3_m(x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad)
    Tt = Tl @ Trep
    return Tt[:3, 3].copy(), Tt[:3, :3].copy()


def save_tcp_calib_json(path: Path | str, T_left: np.ndarray) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    T = np.asarray(T_left, dtype=np.float64).reshape(4, 4)
    payload = {"T_left": T.tolist(), "description": "SE3 left multiply: T_target = T_left @ T_reported_tcp"}
    p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    global _calib_path_mtime
    _calib_path_mtime = None


def main_cli() -> None:
    import argparse

    ap = argparse.ArgumentParser(
        description="由一组六轴+TCP 生成 tcp_calib.json（SE3 左乘）",
        epilog=(
            "含负数关节时请勿写成「--joints-deg -87,...」（会被当成新参数）；"
            "请用等号：--joints-deg=-87.191,89.701,... ；TCP 同理。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--out", type=str, default=str(_default_calib_path()), help="输出 JSON 路径")
    ap.add_argument("--xml", type=str, required=True, help="MuJoCo 模型 XML（含 attachment_site）")
    ap.add_argument("--joints-deg", type=str, help="6 个关节角，逗号分隔，单位度")
    ap.add_argument("--joints-rad", type=str, help="6 个关节角，逗号分隔，单位弧度（与 --joints-deg 二选一）")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument(
        "--tcp-mm-rad",
        type=str,
        help="x,y,z(mm),rx,ry,rz(rad) 逗号分隔共 6 个数",
    )
    g.add_argument(
        "--tcp-mm-deg",
        type=str,
        help="x,y,z(mm),rx,ry,rz(度) 逗号分隔共 6 个数（与示教器一致时常用）",
    )
    args = ap.parse_args()

    import math

    from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS
    from welding_app.backend.simulation.scene_floor_runtime import resolve_model_xml_with_scene_floor

    if args.joints_deg and args.joints_rad:
        raise SystemExit("请只指定 --joints-deg 或 --joints-rad 之一")
    if not args.joints_deg and not args.joints_rad:
        raise SystemExit("需要 --joints-deg 或 --joints-rad")

    if args.joints_deg:
        joints = tuple(math.radians(float(x)) for x in args.joints_deg.split(","))
    else:
        joints = tuple(float(x) for x in args.joints_rad.split(","))

    if len(joints) != 6:
        raise SystemExit("需要恰好 6 个关节角")
    if args.tcp_mm_deg:
        tcp_parts = [float(x) for x in args.tcp_mm_deg.split(",")]
        if len(tcp_parts) != 6:
            raise SystemExit("需要恰好 6 个 TCP 数：x,y,z(mm),rx,ry,rz(度)")
        x_mm, y_mm, z_mm = tcp_parts[0], tcp_parts[1], tcp_parts[2]
        rx = math.radians(tcp_parts[3])
        ry = math.radians(tcp_parts[4])
        rz = math.radians(tcp_parts[5])
    else:
        tcp_parts = [float(x) for x in args.tcp_mm_rad.split(",")]
        if len(tcp_parts) != 6:
            raise SystemExit("需要恰好 6 个 TCP 数：x,y,z(mm),rx,ry,rz(rad)")
        x_mm, y_mm, z_mm, rx, ry, rz = tcp_parts

    xml_path = Path(args.xml)
    if not xml_path.is_file():
        raise SystemExit(f"找不到 XML: {xml_path}")

    model_key = "jaka_A5"
    if "jaka" not in str(xml_path).lower():
        model_key = next(iter(AVAILABLE_MODELS.keys()))
    cfg = AVAILABLE_MODELS.get(model_key, {})
    resolved = resolve_model_xml_with_scene_floor(xml_path, model_key)

    m = mujoco.MjModel.from_xml_path(str(resolved))
    d = mujoco.MjData(m)
    site_id = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, "attachment_site")
    if site_id < 0:
        raise SystemExit("模型中无 attachment_site")

    off = int(cfg.get("qpos_offset", 0))
    nj = int(cfg.get("joints", 6))

    T_cal = calibration_T_left_from_pair(
        m,
        d,
        site_id=site_id,
        qpos_offset=off,
        num_joints=nj,
        joint_rad=joints,
        x_mm=x_mm,
        y_mm=y_mm,
        z_mm=z_mm,
        rx_rad=rx,
        ry_rad=ry,
        rz_rad=rz,
    )
    save_tcp_calib_json(args.out, T_cal)
    print(f"已写入 {args.out}")
    print(T_cal)


if __name__ == "__main__":
    main_cli()
