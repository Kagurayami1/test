from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import open3d as o3d

from registration_app.services.coordinate_transform import validate_rigid_transform
from registration_app.services.point_cloud_filter import DEFAULT_FILTER_CONFIG, filter_registration_points
from registration_app.services.point_cloud_io import filter_finite_points, points_to_open3d_cloud


@dataclass(frozen=True)
class RegistrationStepResult:
    transform: np.ndarray
    fitness: float
    rmse_mm: float
    method: str
    duration_ms: int


def run_centroid_coarse_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
) -> RegistrationStepResult:
    start = time.perf_counter()
    source = filter_registration_points(_validated_points(source_points, "source_points"), DEFAULT_FILTER_CONFIG)
    target = filter_registration_points(_validated_points(target_points, "target_points"), DEFAULT_FILTER_CONFIG)
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = target.mean(axis=0) - source.mean(axis=0)
    duration_ms = int((time.perf_counter() - start) * 1000)
    return RegistrationStepResult(
        transform=transform,
        fitness=1.0,
        rmse_mm=_nearest_neighbor_rmse(source + transform[:3, 3], target),
        method="centroid",
        duration_ms=duration_ms,
    )


def run_fine_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
    initial_transform: np.ndarray,
    *,
    max_correspondence_distance_mm: float = 3.0,
    use_point_to_plane: bool = False,
) -> RegistrationStepResult:
    start = time.perf_counter()
    source_np = filter_registration_points(_validated_points(source_points, "source_points"), DEFAULT_FILTER_CONFIG)
    target_np = filter_registration_points(_validated_points(target_points, "target_points"), DEFAULT_FILTER_CONFIG)
    init = np.asarray(initial_transform, dtype=float)
    if not validate_rigid_transform(init):
        raise ValueError("initial_transform must be a valid 4x4 rigid transform.")

    source = points_to_open3d_cloud(source_np)
    target = points_to_open3d_cloud(target_np)
    seeded_init = _centroid_seed(source_np, target_np, init)

    if use_point_to_plane:
        _estimate_normals(source, max_correspondence_distance_mm)
        _estimate_normals(target, max_correspondence_distance_mm)
        estimation = o3d.pipelines.registration.TransformationEstimationPointToPlane()
        method = "icp_point_to_plane"
    else:
        estimation = o3d.pipelines.registration.TransformationEstimationPointToPoint()
        method = "icp_point_to_point"

    result = o3d.pipelines.registration.registration_icp(
        source=source,
        target=target,
        max_correspondence_distance=float(max_correspondence_distance_mm),
        init=seeded_init,
        estimation_method=estimation,
        criteria=o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=80),
    )
    duration_ms = int((time.perf_counter() - start) * 1000)
    return RegistrationStepResult(
        transform=np.asarray(result.transformation, dtype=float),
        fitness=float(result.fitness),
        rmse_mm=float(result.inlier_rmse),
        method=method,
        duration_ms=duration_ms,
    )


def _validated_points(points: np.ndarray, name: str) -> np.ndarray:
    arr = filter_finite_points(points)
    if arr.shape[0] == 0:
        raise ValueError(f"{name} must have shape (N, 3) and not be empty.")
    return arr


def _centroid_seed(source_points: np.ndarray, target_points: np.ndarray, initial_transform: np.ndarray) -> np.ndarray:
    source_h = np.column_stack((source_points, np.ones(source_points.shape[0], dtype=float)))
    seeded_source = (initial_transform @ source_h.T).T[:, :3]
    centroid_delta = target_points.mean(axis=0) - seeded_source.mean(axis=0)
    correction = np.eye(4, dtype=float)
    correction[:3, 3] = centroid_delta
    return correction @ initial_transform


def _estimate_normals(cloud: o3d.geometry.PointCloud, distance_mm: float) -> None:
    radius = max(float(distance_mm) * 2.5, 1.0)
    cloud.estimate_normals(
        search_param=o3d.geometry.KDTreeSearchParamHybrid(radius=radius, max_nn=40)
    )


def _nearest_neighbor_rmse(source_points: np.ndarray, target_points: np.ndarray) -> float:
    source = points_to_open3d_cloud(source_points)
    target = points_to_open3d_cloud(target_points)
    tree = o3d.geometry.KDTreeFlann(target)
    squared: list[float] = []
    for point in source.points:
        _, _, distances = tree.search_knn_vector_3d(point, 1)
        if distances:
            squared.append(float(distances[0]))
    if not squared:
        return float("inf")
    return float(np.sqrt(np.mean(squared)))
