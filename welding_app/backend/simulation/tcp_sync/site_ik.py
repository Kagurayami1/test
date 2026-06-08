"""实机 TCP → MuJoCo 末端 site 位姿的阻尼最小二乘 IK（位置 + 姿态）。"""

from __future__ import annotations

import math

import numpy as np

import mujoco

try:
    from scipy.spatial.transform import Rotation as _Rotation
except Exception:  # noqa: BLE001
    _Rotation = None


def has_pose_ik_support() -> bool:
    return _Rotation is not None


# 历史：曾用 scipy intrinsic "xyz"，与节卡 jkrc 的 TCP 姿态定义不一致。
TCP_TARGET_EULER_SEQ = "xyz"


def jaka_tcp_rpy_rad_to_rotmat(rx: float, ry: float, rz: float) -> np.ndarray:
    """节卡 ``get_actual_tcp_position`` 的 Rx,Ry,Rz（弧度）→ 世界系 3×3 旋转矩阵。

    与 ``3d_reconstruction/rceshi/coordinate_module.py`` 中 ``ur_tcp_pose2matrix4f``
    一致：**R = Rz(rz) @ Ry(ry) @ Rx(rx)**（该处对角度做了 ``radians()``，此处入参已为弧度）。
    """
    rxs, rxc = math.sin(rx), math.cos(rx)
    rys, ryc = math.sin(ry), math.cos(ry)
    rzs, rzc = math.sin(rz), math.cos(rz)
    rot_x = np.array([[1.0, 0.0, 0.0], [0.0, rxc, -rxs], [0.0, rxs, rxc]], dtype=np.float64)
    rot_y = np.array([[ryc, 0.0, rys], [0.0, 1.0, 0.0], [-rys, 0.0, ryc]], dtype=np.float64)
    rot_z = np.array([[rzc, -rzs, 0.0], [rzs, rzc, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    return rot_z @ rot_y @ rot_x


def jaka_tcp_vendor_axes_fix_mm_rad(
    x_mm: float,
    y_mm: float,
    z_mm: float,
    rx_rad: float,
    ry_rad: float,
    rz_rad: float,
) -> tuple[float, float, float, float, float, float]:
    """节卡 jkrc 与 MuJoCo 基座对齐（经验轴约定）。

    相对 SDK 原始读数：**-X, +Y, -Z**（mm）；**-Rx, +Ry, -Rz**（rad）。
    """
    return (
        -float(x_mm),
        float(y_mm),
        -float(z_mm),
        -float(rx_rad),
        float(ry_rad),
        -float(rz_rad),
    )


def euler_radians_to_matrix(rx: float, ry: float, rz: float) -> np.ndarray:
    """由欧拉角（弧度）得到 3×3 旋转矩阵（与 scipy 序列 ``TCP_TARGET_EULER_SEQ`` 一致）。"""
    if _Rotation is None:
        raise RuntimeError("需要 scipy 才能做 TCP 姿态 IK；请安装 scipy。")
    return _Rotation.from_euler(TCP_TARGET_EULER_SEQ, [rx, ry, rz], degrees=False).as_matrix()


def _site_rotmat(data: mujoco.MjData, site_id: int) -> np.ndarray:
    raw = np.asarray(data.site_xmat, dtype=np.float64)
    if raw.ndim == 2:
        return raw[site_id].reshape(3, 3).copy()
    i0 = site_id * 9
    return raw[i0 : i0 + 9].reshape(3, 3).copy()


def solve_site_pose_ik(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    *,
    site_id: int,
    target_pos_m: np.ndarray,
    target_rotmat: np.ndarray,
    qpos_offset: int,
    qvel_offset: int,
    num_joints: int,
    joint_limits: np.ndarray,
    max_iter: int = 45,
    pos_tol: float = 2e-4,
    rot_tol: float = 2e-3,
) -> bool:
    """迭代阻尼最小二乘：末端 site 跟踪目标位姿。返回是否收敛到容差内。"""
    if site_id < 0 or num_joints < 1:
        return False
    if _Rotation is None:
        raise RuntimeError("需要 scipy 才能做 TCP 姿态 IK；请安装 scipy。")

    off = int(qpos_offset)
    v0 = int(qvel_offset)
    n = int(num_joints)
    tgt_p = np.asarray(target_pos_m, dtype=np.float64).ravel()[:3].copy()
    R_des = np.asarray(target_rotmat, dtype=np.float64).reshape(3, 3)

    jacp = np.zeros((3, model.nv))
    jacr = np.zeros((3, model.nv))

    for _ in range(max_iter):
        mujoco.mj_forward(model, data)
        cur_p = np.asarray(data.site_xpos[site_id], dtype=np.float64).copy()
        cur_R = _site_rotmat(data, site_id)
        err_p = tgt_p - cur_p
        R_err = R_des @ cur_R.T
        rotvec = _Rotation.from_matrix(R_err).as_rotvec()
        if np.linalg.norm(err_p) < pos_tol and np.linalg.norm(rotvec) < rot_tol:
            return True

        if np.linalg.norm(err_p) > 0.08:
            err_p = err_p * (0.08 / (np.linalg.norm(err_p) + 1e-12))
        rn = np.linalg.norm(rotvec)
        if rn > 0.25:
            rotvec = rotvec * (0.25 / rn)

        err = np.concatenate([err_p, 0.45 * rotvec])
        mujoco.mj_jacSite(model, data, jacp, jacr, site_id)
        Jp = jacp[:, v0 : v0 + n]
        Jr = jacr[:, v0 : v0 + n]
        J = np.vstack([Jp, 0.45 * Jr])
        lam = 0.04 + 0.15 * min(float(np.linalg.norm(err)), 0.5)
        try:
            dq = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(6), err)
        except np.linalg.LinAlgError:
            lam *= 4.0
            dq = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(6), err)

        dn = float(np.linalg.norm(dq))
        if dn > 0.18:
            dq *= 0.18 / dn
        for i in range(n):
            lo, hi = float(joint_limits[i, 0]), float(joint_limits[i, 1])
            data.qpos[off + i] = float(np.clip(data.qpos[off + i] + dq[i], lo, hi))

    mujoco.mj_forward(model, data)
    cur_p = np.asarray(data.site_xpos[site_id], dtype=np.float64)
    cur_R = _site_rotmat(data, site_id)
    err_p = tgt_p - cur_p
    rotvec = _Rotation.from_matrix(R_des @ cur_R.T).as_rotvec()
    return bool(np.linalg.norm(err_p) < pos_tol * 3 and np.linalg.norm(rotvec) < rot_tol * 3)


def solve_site_position_ik(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    *,
    site_id: int,
    target_pos_m: np.ndarray,
    qpos_offset: int,
    qvel_offset: int,
    num_joints: int,
    joint_limits: np.ndarray,
    max_iter: int = 35,
    pos_tol: float = 2e-4,
) -> bool:
    """仅位置 IK（无 scipy 姿态时备用，或少于 6 关节时）。"""
    if site_id < 0:
        return False
    off = int(qpos_offset)
    v0 = int(qvel_offset)
    n = int(num_joints)
    tgt = np.asarray(target_pos_m, dtype=np.float64).ravel()[:3].copy()
    jacp = np.zeros((3, model.nv))
    for _ in range(max_iter):
        mujoco.mj_forward(model, data)
        err = tgt - data.site_xpos[site_id]
        if float(np.linalg.norm(err)) < pos_tol:
            return True
        if float(np.linalg.norm(err)) > 0.06:
            err = err * (0.06 / (float(np.linalg.norm(err)) + 1e-12))
        mujoco.mj_jacSite(model, data, jacp, None, site_id)
        J = jacp[:, v0 : v0 + n]
        lam = 0.02 + 0.12 * min(float(np.linalg.norm(err)), 0.2)
        dq = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(3), err)
        dn = float(np.linalg.norm(dq))
        if dn > 0.15:
            dq *= 0.15 / dn
        for i in range(n):
            lo, hi = float(joint_limits[i, 0]), float(joint_limits[i, 1])
            data.qpos[off + i] = float(np.clip(data.qpos[off + i] + dq[i], lo, hi))
    mujoco.mj_forward(model, data)
    return float(np.linalg.norm(tgt - data.site_xpos[site_id])) < pos_tol * 4
