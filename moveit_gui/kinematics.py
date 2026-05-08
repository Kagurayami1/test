from __future__ import annotations

import mujoco
import numpy as np


def joint_bounds(model: mujoco.MjModel) -> tuple[np.ndarray, np.ndarray]:
    lo = model.jnt_range[:, 0].astype(np.float64).copy()
    hi = model.jnt_range[:, 1].astype(np.float64).copy()
    for i in range(model.njnt):
        if lo[i] == 0 and hi[i] == 0:
            lo[i] = -np.pi * 2
            hi[i] = np.pi * 2
    return lo, hi


def rotmat_to_wxyz(r: np.ndarray) -> np.ndarray:
    """旋转矩阵 → 四元数 (w,x,y,z)，Shepperd 方法。"""
    r = np.asarray(r, dtype=np.float64).reshape(3, 3)
    t = np.trace(r)
    if t > 0:
        s = 0.5 / np.sqrt(t + 1.0)
        w = 0.25 / s
        x = (r[2, 1] - r[1, 2]) * s
        y = (r[0, 2] - r[2, 0]) * s
        z = (r[1, 0] - r[0, 1]) * s
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        s = 2.0 * np.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2])
        w = (r[2, 1] - r[1, 2]) / s
        x = 0.25 * s
        y = (r[0, 1] + r[1, 0]) / s
        z = (r[0, 2] + r[2, 0]) / s
    elif r[1, 1] > r[2, 2]:
        s = 2.0 * np.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2])
        w = (r[0, 2] - r[2, 0]) / s
        x = (r[0, 1] + r[1, 0]) / s
        y = 0.25 * s
        z = (r[1, 2] + r[2, 1]) / s
    else:
        s = 2.0 * np.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1])
        w = (r[1, 0] - r[0, 1]) / s
        x = (r[0, 2] + r[2, 0]) / s
        y = (r[1, 2] + r[2, 1]) / s
        z = 0.25 * s
    q = np.array([w, x, y, z], dtype=np.float64)
    return q / max(np.linalg.norm(q), 1e-12)


def fk_site(model: mujoco.MjModel, data: mujoco.MjData, q: np.ndarray, site_id: int) -> np.ndarray:
    data.qpos[:] = q
    mujoco.mj_forward(model, data)
    return np.array(data.site_xpos[site_id], dtype=np.float64)


def ik_position(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    site_id: int,
    target_xyz: np.ndarray,
    q_init: np.ndarray,
) -> tuple[np.ndarray, bool]:
    """阻尼最小二乘数值 IK（仅位置），不依赖 SciPy。"""
    lo, hi = joint_bounds(model)
    t = np.asarray(target_xyz, dtype=np.float64).reshape(3)
    q = np.clip(np.asarray(q_init, dtype=np.float64).copy(), lo, hi)
    nq = model.nq
    jac = np.zeros((3, model.nv), dtype=np.float64)
    jac_m = np.zeros((3, model.nv), dtype=np.float64)
    for _ in range(72):
        data.qpos[:] = q
        mujoco.mj_forward(model, data)
        err = data.site_xpos[site_id] - t
        if float(np.dot(err, err)) < 2.5e-5:
            return q, True
        mujoco.mj_jacSite(model, data, jac, jac_m, site_id)
        j = jac[:, :nq]
        lam = 0.05
        dq = np.linalg.lstsq(j.T @ j + lam * np.eye(nq), -j.T @ err, rcond=None)[0]
        alpha = 0.55
        q = np.clip(q + alpha * dq[:nq], lo, hi)
    return q, False


def is_collision_free(model: mujoco.MjModel, data: mujoco.MjData, q: np.ndarray) -> bool:
    data.qpos[:] = q
    mujoco.mj_forward(model, data)
    return int(data.ncon) == 0


def body_pose_world(
    model: mujoco.MjModel, data: mujoco.MjData, body_name: str
) -> tuple[np.ndarray, np.ndarray]:
    bid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, body_name)
    if bid < 0:
        raise ValueError(f"unknown body: {body_name}")
    p = np.array(data.xpos[bid], dtype=np.float64)
    r = np.array(data.xmat[bid], dtype=np.float64).reshape(3, 3)
    return p, rotmat_to_wxyz(r)


def site_pose_world(
    model: mujoco.MjModel, data: mujoco.MjData, site_id: int
) -> tuple[np.ndarray, np.ndarray]:
    p = np.array(data.site_xpos[site_id], dtype=np.float64)
    r = np.array(data.site_xmat[site_id], dtype=np.float64).reshape(3, 3)
    return p, rotmat_to_wxyz(r)


def pixel_ray(
    scene: mujoco.MjvScene,
    width: int,
    height: int,
    px: float,
    py_top: float,
) -> tuple[np.ndarray, np.ndarray]:
    """屏幕像素（左上为原点）→ 世界系射线起点与单位方向。"""
    head = np.zeros(3, dtype=np.float64)
    forward = np.zeros(3, dtype=np.float64)
    up = np.zeros(3, dtype=np.float64)
    mujoco.mjv_cameraInModel(head, forward, up, scene)
    y_gl = (height - 1) - py_top
    fh = float(mujoco.mjv_frustumHeight(scene))
    aspect = width / max(height, 1)
    rx = (px + 0.5) / max(width, 1) * 2.0 - 1.0
    ry = (y_gl + 0.5) / max(height, 1) * 2.0 - 1.0
    right = np.cross(forward, up)
    rn = np.linalg.norm(right)
    if rn < 1e-9:
        right = np.array([1.0, 0.0, 0.0])
    else:
        right /= rn
    up_c = np.cross(right, forward)
    up_c /= max(np.linalg.norm(up_c), 1e-9)
    direction = forward + rx * aspect * fh * right + ry * fh * up_c
    direction /= max(np.linalg.norm(direction), 1e-9)
    return head, direction


def ray_plane_intersection(
    origin: np.ndarray, direction: np.ndarray, plane_z: float
) -> np.ndarray | None:
    """与水平面 z = plane_z 的交点（用于简易拖拽）。"""
    o = np.asarray(origin, dtype=np.float64)
    d = np.asarray(direction, dtype=np.float64)
    if abs(d[2]) < 1e-6:
        return None
    t = (plane_z - o[2]) / d[2]
    if t <= 0:
        return None
    return o + t * d
