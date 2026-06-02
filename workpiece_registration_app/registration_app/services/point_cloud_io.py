from __future__ import annotations

from pathlib import Path

import numpy as np
import open3d as o3d


def load_point_cloud_points(path: Path, *, voxel_size_mm: float = 0.0) -> np.ndarray:
    cloud = o3d.io.read_point_cloud(str(path))
    if cloud.is_empty():
        raise ValueError(f"Point cloud is empty or unsupported: {path}")
    if voxel_size_mm > 0.0:
        cloud = cloud.voxel_down_sample(float(voxel_size_mm))
    points = filter_finite_points(np.asarray(cloud.points, dtype=float))
    if points.shape[0] == 0:
        raise ValueError(f"Point cloud has no valid XYZ points: {path}")
    return points


def points_to_open3d_cloud(points: np.ndarray) -> o3d.geometry.PointCloud:
    pts = filter_finite_points(points)
    if pts.shape[0] == 0:
        raise ValueError("Points must have shape (N, 3) and not be empty.")
    cloud = o3d.geometry.PointCloud()
    cloud.points = o3d.utility.Vector3dVector(pts)
    return cloud


def downsample_points(points: np.ndarray, voxel_size_mm: float) -> np.ndarray:
    pts = filter_finite_points(points)
    if voxel_size_mm <= 0.0:
        return pts
    cloud = points_to_open3d_cloud(pts)
    return np.asarray(cloud.voxel_down_sample(float(voxel_size_mm)).points, dtype=float)


def filter_finite_points(points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError("Points must have shape (N, 3).")
    if pts.shape[0] == 0:
        return pts
    return pts[np.isfinite(pts).all(axis=1)]
