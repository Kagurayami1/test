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
    extract_top_visible_layer: bool = False
    top_layer_grid_mm: float = 3.0
    top_layer_z_band_mm: float = 4.0
    filter_camera_facing_normals: bool = False
    camera_facing_normal_z_max: float = -0.35


DEFAULT_FILTER_CONFIG = PointCloudFilterConfig()
TARGET_FILTER_CONFIG = PointCloudFilterConfig(
    remove_dominant_plane=True,
    min_plane_points=80,
    extract_top_visible_layer=True,
    filter_camera_facing_normals=False,
)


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

    if config.extract_top_visible_layer:
        points_after_plane = np.asarray(cloud.points, dtype=float)
        if looks_like_top_down_scan(points_after_plane):
            cloud = _extract_top_visible_layer(
                cloud,
                grid_mm=config.top_layer_grid_mm,
                z_band_mm=config.top_layer_z_band_mm,
            )

    if config.filter_camera_facing_normals and len(cloud.points) >= 8:
        cloud = _filter_camera_facing_points(cloud, config.camera_facing_normal_z_max)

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


def looks_like_top_down_scan(points: np.ndarray) -> bool:
    """True when the cloud is thin in Z relative to XY (typical top-down capture)."""
    pts = filter_finite_points(points)
    if pts.shape[0] < 20:
        return False
    z_range = float(np.ptp(pts[:, 2]))
    xy_extent = float(max(np.ptp(pts[:, 0]), np.ptp(pts[:, 1]), 1e-6))
    return (z_range / xy_extent) < 0.42


def extract_top_visible_layer(
    points: np.ndarray,
    *,
    grid_mm: float = 3.0,
    z_band_mm: float = 4.0,
) -> np.ndarray:
    """Keep the highest-Z points in each XY grid cell (top shell for top-down capture)."""
    pts = filter_finite_points(points)
    if pts.shape[0] == 0:
        return pts
    grid_mm = max(float(grid_mm), 1e-6)
    z_band_mm = max(float(z_band_mm), 0.0)
    cell_keys = np.floor(pts[:, :2] / grid_mm).astype(np.int64)
    keep_indices: list[int] = []
    unique_keys = np.unique(cell_keys, axis=0)
    for key in unique_keys:
        mask = np.all(cell_keys == key, axis=1)
        indices = np.flatnonzero(mask)
        z_max = float(np.max(pts[indices, 2]))
        for idx in indices:
            if pts[idx, 2] >= z_max - z_band_mm:
                keep_indices.append(int(idx))
    if not keep_indices:
        return pts
    return pts[np.asarray(keep_indices, dtype=int)]


def _extract_top_visible_layer(
    cloud: o3d.geometry.PointCloud,
    *,
    grid_mm: float,
    z_band_mm: float,
) -> o3d.geometry.PointCloud:
    points = np.asarray(cloud.points, dtype=float)
    if points.shape[0] == 0:
        return cloud
    filtered = extract_top_visible_layer(points, grid_mm=grid_mm, z_band_mm=z_band_mm)
    if filtered.shape[0] == 0:
        return cloud
    return points_to_open3d_cloud(filtered)


def _filter_camera_facing_points(
    cloud: o3d.geometry.PointCloud,
    normal_z_max: float,
) -> o3d.geometry.PointCloud:
    if len(cloud.points) < 8:
        return cloud
    working = o3d.geometry.PointCloud(cloud)
    working.estimate_normals(
        search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=6.0, max_nn=30)
    )
    working.orient_normals_towards_camera_location(camera_location=np.array([0.0, 0.0, 0.0]))
    normals = np.asarray(working.normals, dtype=float)
    keep = normals[:, 2] <= float(normal_z_max)
    if int(np.count_nonzero(keep)) < max(8, len(keep) // 20):
        return cloud
    filtered = working.select_by_index(np.flatnonzero(keep))
    return filtered if len(filtered.points) > 0 else cloud
