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


DEFAULT_FILTER_CONFIG = PointCloudFilterConfig()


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
