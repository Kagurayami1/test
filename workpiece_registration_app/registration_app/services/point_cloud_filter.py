from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import open3d as o3d

from registration_app.services.point_cloud_io import filter_finite_points, points_to_open3d_cloud


@dataclass(frozen=True)
class PointCloudFilterConfig:
    voxel_size_mm: float = 0.5
    nb_neighbors: int = 24
    std_ratio: float = 2.0
    max_points: int = 160_000
    remove_dominant_plane: bool = False
    plane_distance_mm: float = 0.8
    min_plane_points: int = 120
    max_plane_removal_ratio: float = 0.985


DEFAULT_FILTER_CONFIG = PointCloudFilterConfig()
TARGET_FILTER_CONFIG = PointCloudFilterConfig(remove_dominant_plane=True, min_plane_points=80)


def filter_registration_points(
    points: np.ndarray,
    config: PointCloudFilterConfig = DEFAULT_FILTER_CONFIG,
) -> np.ndarray:
    filtered = filter_finite_points(points)
    if filtered.shape[0] == 0:
        raise ValueError("Point cloud has no finite XYZ points after filtering.")

    cloud = points_to_open3d_cloud(filtered)
    if config.voxel_size_mm > 0.0:
        cloud = cloud.voxel_down_sample(float(config.voxel_size_mm))

    if config.remove_dominant_plane:
        cloud = _remove_dominant_plane(cloud, config)

    if len(cloud.points) >= max(config.nb_neighbors + 2, 8):
        cloud, keep = cloud.remove_statistical_outlier(
            nb_neighbors=max(int(config.nb_neighbors), 2),
            std_ratio=max(float(config.std_ratio), 0.1),
        )
        if len(keep) == 0:
            cloud = points_to_open3d_cloud(filtered)

    out = np.asarray(cloud.points, dtype=float)
    if config.max_points > 0 and out.shape[0] > config.max_points:
        step = int(np.ceil(out.shape[0] / config.max_points))
        out = out[::step]
    if out.shape[0] == 0:
        raise ValueError("Point cloud is empty after filtering.")
    return out


def _remove_dominant_plane(
    cloud: o3d.geometry.PointCloud,
    config: PointCloudFilterConfig,
) -> o3d.geometry.PointCloud:
    point_count = len(cloud.points)
    if point_count < max(config.min_plane_points, 3):
        return cloud
    try:
        _, inliers = cloud.segment_plane(
            distance_threshold=max(float(config.plane_distance_mm), 1e-6),
            ransac_n=3,
            num_iterations=800,
        )
    except RuntimeError:
        return cloud
    if len(inliers) < config.min_plane_points:
        return cloud
    removal_ratio = len(inliers) / max(point_count, 1)
    if removal_ratio >= config.max_plane_removal_ratio:
        return cloud
    filtered = cloud.select_by_index(inliers, invert=True)
    return filtered if len(filtered.points) > 0 else cloud
