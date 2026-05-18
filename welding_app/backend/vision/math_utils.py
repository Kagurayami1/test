from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def is_valid_homogeneous_matrix(matrix: np.ndarray, atol: float = 1e-6) -> bool:
    if matrix.shape != (4, 4):
        return False
    return np.allclose(matrix[3, :], np.array([0.0, 0.0, 0.0, 1.0]), atol=atol)


def rotation_matrix_from_xyz_extrinsic(
    rx: float,
    ry: float,
    rz: float,
    *,
    degrees: bool = True,
) -> np.ndarray:
    if degrees:
        rx, ry, rz = math.radians(rx), math.radians(ry), math.radians(rz)

    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    r_x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=float)
    r_y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=float)
    r_z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=float)
    return r_z @ r_y @ r_x


def homogeneous_from_xyzrpy(
    xyzrpy: Iterable[float],
    *,
    angle_unit: str = "deg",
    euler_order: str = "XYZ",
    euler_type: str = "extrinsic",
) -> np.ndarray:
    values = np.array(list(xyzrpy), dtype=float)
    if values.shape != (6,):
        raise ValueError("Pose must contain exactly 6 values: x,y,z,Rx,Ry,Rz.")

    if euler_order.upper() != "XYZ" or euler_type.lower() != "extrinsic":
        raise ValueError("Only XYZ extrinsic Euler is supported.")

    degrees = angle_unit.lower() in {"deg", "degree", "degrees"}
    transform = np.eye(4, dtype=float)
    transform[:3, :3] = rotation_matrix_from_xyz_extrinsic(
        values[3], values[4], values[5], degrees=degrees
    )
    transform[:3, 3] = values[:3]
    return transform


def validate_rotation_matrix(rotation: np.ndarray, atol: float = 1e-4) -> bool:
    if rotation.shape != (3, 3):
        return False
    should_be_identity = rotation.T @ rotation
    det = np.linalg.det(rotation)
    return np.allclose(should_be_identity, np.eye(3), atol=atol) and np.isclose(det, 1.0, atol=atol)


def project_to_rotation_matrix(rotation: np.ndarray) -> np.ndarray:
    if rotation.shape != (3, 3):
        raise ValueError("Rotation matrix must be 3x3.")

    u, _, vh = np.linalg.svd(rotation)
    projected = u @ vh
    if np.linalg.det(projected) < 0:
        u[:, -1] *= -1.0
        projected = u @ vh
    return projected


def transform_points(points: np.ndarray, transform: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError("Point cloud must be an Nx3 array.")
    if transform.shape != (4, 4):
        raise ValueError("Transform must be 4x4.")
    homogeneous = np.column_stack([pts, np.ones(len(pts), dtype=float)])
    return (homogeneous @ transform.T)[:, :3]

