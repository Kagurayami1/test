from __future__ import annotations

import math

import numpy as np


def validate_rigid_transform(matrix: np.ndarray, atol: float = 1e-6) -> bool:
    arr = np.asarray(matrix, dtype=float)
    if arr.shape != (4, 4):
        return False
    if not np.isfinite(arr).all():
        return False
    if not np.allclose(arr[3, :], np.array([0.0, 0.0, 0.0, 1.0]), atol=atol):
        return False
    rotation = arr[:3, :3]
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=atol):
        return False
    return bool(np.isclose(np.linalg.det(rotation), 1.0, atol=atol))


def matrix_to_pos_quat_wxyz(matrix: np.ndarray) -> tuple[list[float], list[float]]:
    arr = np.asarray(matrix, dtype=float)
    if not validate_rigid_transform(arr):
        raise ValueError("Expected a valid 4x4 rigid transform.")
    pos = [float(v) for v in arr[:3, 3].tolist()]
    quat = rotation_matrix_to_quat_wxyz(arr[:3, :3])
    return pos, quat


def rotation_matrix_to_quat_wxyz(rotation: np.ndarray) -> list[float]:
    r = np.asarray(rotation, dtype=float)
    if r.shape != (3, 3):
        raise ValueError("Rotation matrix must be 3x3.")

    trace = float(np.trace(r))
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        w = 0.25 * s
        x = (r[2, 1] - r[1, 2]) / s
        y = (r[0, 2] - r[2, 0]) / s
        z = (r[1, 0] - r[0, 1]) / s
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        s = math.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2]) * 2.0
        w = (r[2, 1] - r[1, 2]) / s
        x = 0.25 * s
        y = (r[0, 1] + r[1, 0]) / s
        z = (r[0, 2] + r[2, 0]) / s
    elif r[1, 1] > r[2, 2]:
        s = math.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2]) * 2.0
        w = (r[0, 2] - r[2, 0]) / s
        x = (r[0, 1] + r[1, 0]) / s
        y = 0.25 * s
        z = (r[1, 2] + r[2, 1]) / s
    else:
        s = math.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1]) * 2.0
        w = (r[1, 0] - r[0, 1]) / s
        x = (r[0, 2] + r[2, 0]) / s
        y = (r[1, 2] + r[2, 1]) / s
        z = 0.25 * s

    quat = np.array([w, x, y, z], dtype=float)
    norm = float(np.linalg.norm(quat))
    if norm <= 1e-12:
        raise ValueError("Rotation matrix produced a zero quaternion.")
    quat /= norm
    if quat[0] < 0.0:
        quat *= -1.0
    return [float(v) for v in quat.tolist()]


def apply_transform(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError("Points must have shape (N, 3).")
    arr = np.asarray(matrix, dtype=float)
    if not validate_rigid_transform(arr):
        raise ValueError("Expected a valid 4x4 rigid transform.")
    homogeneous = np.column_stack((pts, np.ones(pts.shape[0], dtype=float)))
    transformed = (arr @ homogeneous.T).T
    return transformed[:, :3]
