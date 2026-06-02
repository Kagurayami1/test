from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import open3d as o3d

from registration_app.services.coordinate_transform import validate_rigid_transform
from registration_app.services.point_cloud_filter import (
    DEFAULT_FILTER_CONFIG,
    TARGET_FILTER_CONFIG,
    filter_registration_points,
)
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
    target = filter_registration_points(_validated_points(target_points, "target_points"), TARGET_FILTER_CONFIG)
    transform, method, fitness, rmse = _try_feature_coarse_registration(source, target)
    if transform is None:
        transform = np.eye(4, dtype=float)
        transform[:3, 3] = target.mean(axis=0) - source.mean(axis=0)
        method = "centroid"
        fitness = 1.0
        rmse = _nearest_neighbor_rmse(source + transform[:3, 3], target)
    duration_ms = int((time.perf_counter() - start) * 1000)
    return RegistrationStepResult(
        transform=transform,
        fitness=fitness,
        rmse_mm=rmse,
        method=method,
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
    target_np = filter_registration_points(_validated_points(target_points, "target_points"), TARGET_FILTER_CONFIG)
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


def _try_feature_coarse_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
) -> tuple[np.ndarray | None, str, float, float]:
    if source_points.shape[0] < 20 or target_points.shape[0] < 20:
        return None, "", 0.0, float("inf")

    source_extent = np.ptp(source_points, axis=0)
    target_extent = np.ptp(target_points, axis=0)
    model_scale = max(float(np.linalg.norm(source_extent)), float(np.linalg.norm(target_extent)), 1.0)
    base_voxel = max(model_scale * 0.035, 1.0)

    best: tuple[np.ndarray, str, float, float] | None = None
    for scale in (0.7, 1.0, 1.4):
        voxel = base_voxel * scale
        try:
            source_down, source_fpfh = _preprocess_feature_cloud(source_points, voxel)
            target_down, target_fpfh = _preprocess_feature_cloud(target_points, voxel)
            if len(source_down.points) < 8 or len(target_down.points) < 8:
                continue
            distance = max(voxel * 2.5, 2.0)
            result = o3d.pipelines.registration.registration_ransac_based_on_feature_matching(
                source_down,
                target_down,
                source_fpfh,
                target_fpfh,
                True,
                distance,
                o3d.pipelines.registration.TransformationEstimationPointToPoint(False),
                3,
                [
                    o3d.pipelines.registration.CorrespondenceCheckerBasedOnDistance(distance),
                    o3d.pipelines.registration.CorrespondenceCheckerBasedOnEdgeLength(0.9),
                ],
                o3d.pipelines.registration.RANSACConvergenceCriteria(80_000, 500),
            )
            transform = np.asarray(result.transformation, dtype=float)
            if not validate_rigid_transform(transform):
                continue
            refined = _refine_once(source_points, target_points, transform, max(voxel * 1.8, 2.0))
            candidate = (
                refined.transform,
                f"fpfh_ransac_voxel_{voxel:.2f}",
                refined.fitness,
                refined.rmse_mm,
            )
            if best is None or _is_better_registration(candidate[2], candidate[3], best[2], best[3]):
                best = candidate
        except Exception:
            continue

    if best is None:
        return None, "", 0.0, float("inf")
    return best


def _preprocess_feature_cloud(points: np.ndarray, voxel_mm: float):
    cloud = points_to_open3d_cloud(points)
    down = cloud.voxel_down_sample(float(voxel_mm))
    _estimate_normals(down, voxel_mm)
    fpfh = o3d.pipelines.registration.compute_fpfh_feature(
        down,
        o3d.geometry.KDTreeSearchParamHybrid(
            radius=max(voxel_mm * 5.0, 2.0),
            max_nn=100,
        ),
    )
    return down, fpfh


def _refine_once(
    source_points: np.ndarray,
    target_points: np.ndarray,
    initial_transform: np.ndarray,
    distance_mm: float,
) -> RegistrationStepResult:
    source = points_to_open3d_cloud(source_points)
    target = points_to_open3d_cloud(target_points)
    result = o3d.pipelines.registration.registration_icp(
        source=source,
        target=target,
        max_correspondence_distance=float(distance_mm),
        init=initial_transform,
        estimation_method=o3d.pipelines.registration.TransformationEstimationPointToPoint(),
        criteria=o3d.pipelines.registration.ICPConvergenceCriteria(max_iteration=40),
    )
    return RegistrationStepResult(
        transform=np.asarray(result.transformation, dtype=float),
        fitness=float(result.fitness),
        rmse_mm=float(result.inlier_rmse),
        method="icp_refine",
        duration_ms=0,
    )


def _is_better_registration(fitness: float, rmse: float, best_fitness: float, best_rmse: float) -> bool:
    if fitness > best_fitness + 1e-6:
        return True
    if abs(fitness - best_fitness) <= 1e-6 and rmse < best_rmse:
        return True
    return False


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
