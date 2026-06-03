from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import open3d as o3d

from registration_app.config import (
    TOP_DOWN_LAYER_GRID_MM,
    TOP_DOWN_LAYER_Z_BAND_MM,
    TOP_DOWN_REGISTRATION,
)
from registration_app.services.coordinate_transform import validate_rigid_transform
from registration_app.services.point_cloud_filter import (
    DEFAULT_FILTER_CONFIG,
    PointCloudFilterConfig,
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
    global_fitness: float = 0.0
    global_rmse_mm: float = float("inf")
    up_alignment: float = 0.0
    rotation_trace: float = 3.0


def prepare_registration_points(
    source_points: np.ndarray,
    target_points: np.ndarray,
    *,
    source_config: PointCloudFilterConfig = DEFAULT_FILTER_CONFIG,
    target_config: PointCloudFilterConfig = TARGET_FILTER_CONFIG,
    top_down_registration: bool = TOP_DOWN_REGISTRATION,
    top_layer_grid_mm: float = TOP_DOWN_LAYER_GRID_MM,
    top_layer_z_band_mm: float = TOP_DOWN_LAYER_Z_BAND_MM,
) -> tuple[np.ndarray, np.ndarray]:
    """Filter source (STL sample) and target (scan) clouds for registration."""
    return _prepare_registration_points(
        source_points,
        target_points,
        source_config=source_config,
        target_config=target_config,
        top_down_registration=top_down_registration,
        top_layer_grid_mm=top_layer_grid_mm,
        top_layer_z_band_mm=top_layer_z_band_mm,
    )


def run_centroid_coarse_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
    *,
    already_prepared: bool = False,
    use_feature_registration: bool = True,
    feature_voxel_ratio: float = 0.022,
    ransac_iterations: int = 120_000,
    ransac_confidence_checks: int = 800,
    top_down_registration: bool = TOP_DOWN_REGISTRATION,
    top_layer_grid_mm: float = TOP_DOWN_LAYER_GRID_MM,
    top_layer_z_band_mm: float = TOP_DOWN_LAYER_Z_BAND_MM,
) -> RegistrationStepResult:
    start = time.perf_counter()
    if already_prepared:
        source = _validated_points(source_points, "source_points")
        target = _validated_points(target_points, "target_points")
    else:
        source, target = _prepare_registration_points(source_points, target_points)
    model_scale = _model_scale_mm(source, target)
    eval_dist = _evaluation_distance_mm(model_scale)

    candidates: list[tuple[np.ndarray, str]] = []
    if use_feature_registration:
        feature_transform, feature_method = _try_feature_coarse_registration(
            source,
            target,
            model_scale,
            feature_voxel_ratio=feature_voxel_ratio,
            ransac_iterations=ransac_iterations,
            ransac_confidence_checks=ransac_confidence_checks,
            top_down_registration=top_down_registration,
            top_layer_grid_mm=top_layer_grid_mm,
            top_layer_z_band_mm=top_layer_z_band_mm,
        )
        if feature_transform is not None:
            candidates.append((feature_transform, feature_method))
    candidates.append((_centroid_transform(source, target), "centroid"))

    best = _pick_best_candidate(
        source,
        target,
        candidates,
        eval_dist,
        top_down_registration=top_down_registration,
        top_layer_grid_mm=top_layer_grid_mm,
        top_layer_z_band_mm=top_layer_z_band_mm,
    )
    duration_ms = int((time.perf_counter() - start) * 1000)
    return RegistrationStepResult(
        transform=best.transform,
        fitness=best.fitness,
        rmse_mm=best.rmse_mm,
        method=best.method,
        duration_ms=duration_ms,
        global_fitness=best.global_fitness,
        global_rmse_mm=best.global_rmse_mm,
        up_alignment=best.up_alignment,
        rotation_trace=best.rotation_trace,
    )


def run_fine_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
    initial_transform: np.ndarray,
    *,
    max_correspondence_distance_mm: float = 3.0,
    use_point_to_plane: bool = True,
    already_prepared: bool = False,
    icp_max_iteration: int = 80,
    top_down_registration: bool = TOP_DOWN_REGISTRATION,
    top_layer_grid_mm: float = TOP_DOWN_LAYER_GRID_MM,
    top_layer_z_band_mm: float = TOP_DOWN_LAYER_Z_BAND_MM,
) -> RegistrationStepResult:
    start = time.perf_counter()
    if already_prepared:
        source = _validated_points(source_points, "source_points")
        target = _validated_points(target_points, "target_points")
    else:
        source, target = _prepare_registration_points(source_points, target_points)
    init = np.asarray(initial_transform, dtype=float)
    if not validate_rigid_transform(init):
        raise ValueError("initial_transform must be a valid 4x4 rigid transform.")

    model_scale = _model_scale_mm(source, target)
    eval_dist = _evaluation_distance_mm(model_scale)
    seeded_candidates = _seed_candidates(source, target, init, model_scale)

    best: RegistrationStepResult | None = _score_registration(
        source,
        target,
        init,
        method="initial",
        duration_ms=0,
        inlier_fitness=0.0,
        inlier_rmse_mm=float("inf"),
        eval_distance_mm=eval_dist,
        top_down_registration=top_down_registration,
        top_layer_grid_mm=top_layer_grid_mm,
        top_layer_z_band_mm=top_layer_z_band_mm,
    )
    for candidate_init, seed_label in seeded_candidates:
        refined = _multi_scale_icp(
            source,
            target,
            candidate_init,
            model_scale=model_scale,
            finest_distance_mm=max(float(max_correspondence_distance_mm), 2.0),
            use_point_to_plane=use_point_to_plane,
            anchor_transform=init,
            limit_anchor_drift=not _is_identity_transform(init),
            icp_max_iteration=icp_max_iteration,
        )
        method = f"{refined.method}+{seed_label}" if seed_label else refined.method
        scored = _score_registration(
            source,
            target,
            refined.transform,
            method=method,
            duration_ms=0,
            inlier_fitness=refined.fitness,
            inlier_rmse_mm=refined.rmse_mm,
            eval_distance_mm=eval_dist,
            top_down_registration=top_down_registration,
            top_layer_grid_mm=top_layer_grid_mm,
            top_layer_z_band_mm=top_layer_z_band_mm,
        )
        if best is None or _is_better_registration(
            scored.global_fitness,
            scored.global_rmse_mm,
            best.global_fitness,
            best.global_rmse_mm,
            scored.up_alignment,
            best.up_alignment,
            scored.rotation_trace,
            best.rotation_trace,
        ):
            best = scored

    if best is None:
        raise RuntimeError("Fine registration produced no valid transform.")
    duration_ms = int((time.perf_counter() - start) * 1000)
    return RegistrationStepResult(
        transform=best.transform,
        fitness=best.fitness,
        rmse_mm=best.rmse_mm,
        method=best.method,
        duration_ms=duration_ms,
        global_fitness=best.global_fitness,
        global_rmse_mm=best.global_rmse_mm,
        up_alignment=best.up_alignment,
        rotation_trace=best.rotation_trace,
    )


def run_local_roi_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
    initial_transform: np.ndarray,
    *,
    roi_distance_mm: float = 10.0,
    max_correspondence_distance_mm: float = 2.0,
    use_point_to_plane: bool = True,
    already_prepared: bool = False,
    icp_max_iteration: int = 120,
    top_down_registration: bool = TOP_DOWN_REGISTRATION,
    top_layer_grid_mm: float = TOP_DOWN_LAYER_GRID_MM,
    top_layer_z_band_mm: float = TOP_DOWN_LAYER_Z_BAND_MM,
) -> RegistrationStepResult:
    start = time.perf_counter()
    if already_prepared:
        source = _validated_points(source_points, "source_points")
        target = _validated_points(target_points, "target_points")
    else:
        source, target = _prepare_registration_points(source_points, target_points)
    init = np.asarray(initial_transform, dtype=float)
    if not validate_rigid_transform(init):
        raise ValueError("initial_transform must be a valid 4x4 rigid transform.")

    roi_source, roi_target = _local_roi_points(source, target, init, float(roi_distance_mm))
    if roi_source.shape[0] < 8 or roi_target.shape[0] < 8:
        raise ValueError("Local ROI has too few points for refinement.")

    model_scale = _model_scale_mm(roi_source, roi_target)
    refined = _multi_scale_icp(
        roi_source,
        roi_target,
        init,
        model_scale=model_scale,
        finest_distance_mm=max(float(max_correspondence_distance_mm), 0.5),
        use_point_to_plane=use_point_to_plane,
        anchor_transform=init,
        limit_anchor_drift=True,
        icp_max_iteration=icp_max_iteration,
    )
    eval_dist = max(float(max_correspondence_distance_mm), 0.5)
    scored = _score_registration(
        source,
        target,
        refined.transform,
        method=f"local_roi+{refined.method}",
        duration_ms=int((time.perf_counter() - start) * 1000),
        inlier_fitness=refined.fitness,
        inlier_rmse_mm=refined.rmse_mm,
        eval_distance_mm=eval_dist,
        top_down_registration=top_down_registration,
        top_layer_grid_mm=top_layer_grid_mm,
        top_layer_z_band_mm=top_layer_z_band_mm,
    )
    return scored


def _try_feature_coarse_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
    model_scale: float,
    *,
    feature_voxel_ratio: float,
    ransac_iterations: int,
    ransac_confidence_checks: int,
    top_down_registration: bool,
    top_layer_grid_mm: float,
    top_layer_z_band_mm: float,
) -> tuple[np.ndarray | None, str]:
    if source_points.shape[0] < 20 or target_points.shape[0] < 20:
        return None, ""

    base_voxel = float(np.clip(model_scale * max(float(feature_voxel_ratio), 1e-4), 1.5, 12.0))
    best: RegistrationStepResult | None = None
    eval_dist = _evaluation_distance_mm(model_scale)

    for scale in (0.6, 1.0, 1.5, 2.0):
        voxel = base_voxel * scale
        try:
            source_down, source_fpfh = _preprocess_feature_cloud(source_points, voxel)
            target_down, target_fpfh = _preprocess_feature_cloud(target_points, voxel)
            if len(source_down.points) < 8 or len(target_down.points) < 8:
                continue
            distance = max(voxel * 2.5, 2.0)
            for transform, method in _feature_registration_candidates(
                source_down,
                target_down,
                source_fpfh,
                target_fpfh,
                distance,
                ransac_iterations=max(int(ransac_iterations), 100),
                ransac_confidence_checks=max(int(ransac_confidence_checks), 10),
            ):
                refined = _multi_scale_icp(
                    source_points,
                    target_points,
                    transform,
                    model_scale=model_scale,
                    finest_distance_mm=max(voxel * 2.0, 4.0),
                    use_point_to_plane=False,
                    anchor_transform=transform,
                    limit_anchor_drift=False,
                )
                scored = _score_registration(
                    source_points,
                    target_points,
                    refined.transform,
                    method=f"fpfh_{method}_voxel_{voxel:.2f}",
                    duration_ms=0,
                    inlier_fitness=refined.fitness,
                    inlier_rmse_mm=refined.rmse_mm,
                    eval_distance_mm=eval_dist,
                    top_down_registration=top_down_registration,
                    top_layer_grid_mm=top_layer_grid_mm,
                    top_layer_z_band_mm=top_layer_z_band_mm,
                )
                if best is None or _is_better_registration(
                    scored.global_fitness,
                    scored.global_rmse_mm,
                    best.global_fitness,
                    best.global_rmse_mm,
                    scored.up_alignment,
                    best.up_alignment,
                    scored.rotation_trace,
                    best.rotation_trace,
                ):
                    best = scored
        except Exception:
            continue

    if best is None:
        return None, ""
    return best.transform, best.method


def _multi_scale_icp(
    source_points: np.ndarray,
    target_points: np.ndarray,
    initial_transform: np.ndarray,
    *,
    model_scale: float,
    finest_distance_mm: float,
    use_point_to_plane: bool,
    anchor_transform: np.ndarray | None = None,
    limit_anchor_drift: bool = False,
    icp_max_iteration: int = 80,
) -> RegistrationStepResult:
    current = np.asarray(initial_transform, dtype=float).copy()
    schedule = _icp_distance_schedule(model_scale, finest_distance_mm)
    last = RegistrationStepResult(
        transform=current,
        fitness=0.0,
        rmse_mm=float("inf"),
        method="icp_multiscale",
        duration_ms=0,
    )

    for index, distance_mm in enumerate(schedule):
        point_to_plane = use_point_to_plane and index >= max(len(schedule) - 2, 0)
        voxel_mm = _icp_voxel_for_distance(distance_mm)
        source = _downsample_cloud_for_icp(source_points, voxel_mm, need_normals=point_to_plane)
        target = _downsample_cloud_for_icp(target_points, voxel_mm, need_normals=point_to_plane)
        if len(source.points) < 8 or len(target.points) < 8:
            continue
        if point_to_plane:
            estimation = o3d.pipelines.registration.TransformationEstimationPointToPlane()
            method = "icp_point_to_plane"
        else:
            estimation = o3d.pipelines.registration.TransformationEstimationPointToPoint()
            method = "icp_point_to_point"

        result = _run_icp_step(
            source,
            target,
            current,
            distance_mm=distance_mm,
            model_scale=model_scale,
            estimation=estimation,
            max_iteration=icp_max_iteration,
        )
        if result is None and point_to_plane:
            result = _run_icp_step(
                source,
                target,
                current,
                distance_mm=distance_mm,
                model_scale=model_scale,
                estimation=o3d.pipelines.registration.TransformationEstimationPointToPoint(),
                max_iteration=icp_max_iteration,
            )
            method = "icp_point_to_point"
        if result is None:
            continue
        candidate = np.asarray(result.transformation, dtype=float)
        if limit_anchor_drift and anchor_transform is not None:
            if not _is_plausible_anchor_drift(
                anchor_transform,
                candidate,
                model_scale=model_scale,
                finest_distance_mm=finest_distance_mm,
            ):
                continue
        current = candidate
        last = RegistrationStepResult(
            transform=current,
            fitness=float(result.fitness),
            rmse_mm=float(result.inlier_rmse),
            method=method,
            duration_ms=0,
        )

    return RegistrationStepResult(
        transform=current,
        fitness=last.fitness,
        rmse_mm=last.rmse_mm,
        method="icp_multiscale",
        duration_ms=0,
    )


def _pick_best_candidate(
    source_points: np.ndarray,
    target_points: np.ndarray,
    candidates: list[tuple[np.ndarray, str]],
    eval_distance_mm: float,
    *,
    top_down_registration: bool,
    top_layer_grid_mm: float,
    top_layer_z_band_mm: float,
) -> RegistrationStepResult:
    best: RegistrationStepResult | None = None
    for transform, label in candidates:
        if not validate_rigid_transform(transform):
            continue
        scored = _score_registration(
            source_points,
            target_points,
            transform,
            method=label,
            duration_ms=0,
            inlier_fitness=0.0,
            inlier_rmse_mm=float("inf"),
            eval_distance_mm=eval_distance_mm,
            top_down_registration=top_down_registration,
            top_layer_grid_mm=top_layer_grid_mm,
            top_layer_z_band_mm=top_layer_z_band_mm,
        )
        if best is None or _is_better_registration(
            scored.global_fitness,
            scored.global_rmse_mm,
            best.global_fitness,
            best.global_rmse_mm,
            scored.up_alignment,
            best.up_alignment,
            scored.rotation_trace,
            best.rotation_trace,
        ):
            best = scored

    if best is None:
        transform = _centroid_transform(source_points, target_points)
        return _score_registration(
            source_points,
            target_points,
            transform,
            method="centroid",
            duration_ms=0,
            inlier_fitness=0.0,
            inlier_rmse_mm=float("inf"),
            eval_distance_mm=eval_distance_mm,
            top_down_registration=top_down_registration,
            top_layer_grid_mm=top_layer_grid_mm,
            top_layer_z_band_mm=top_layer_z_band_mm,
        )
    return best


def _score_registration(
    source_points: np.ndarray,
    target_points: np.ndarray,
    transform: np.ndarray,
    *,
    method: str,
    duration_ms: int,
    inlier_fitness: float,
    inlier_rmse_mm: float,
    eval_distance_mm: float,
    top_down_registration: bool,
    top_layer_grid_mm: float,
    top_layer_z_band_mm: float,
) -> RegistrationStepResult:
    global_fitness, global_rmse_mm = evaluate_registration_global(
        source_points,
        target_points,
        transform,
        max_correspondence_distance_mm=eval_distance_mm,
        top_down_registration=top_down_registration,
        top_layer_grid_mm=top_layer_grid_mm,
        top_layer_z_band_mm=top_layer_z_band_mm,
    )
    rotation = np.asarray(transform, dtype=float)[:3, :3]
    return RegistrationStepResult(
        transform=np.asarray(transform, dtype=float),
        fitness=float(inlier_fitness),
        rmse_mm=float(inlier_rmse_mm),
        method=method,
        duration_ms=duration_ms,
        global_fitness=global_fitness,
        global_rmse_mm=global_rmse_mm,
        up_alignment=_up_alignment_score(source_points, target_points, transform),
        rotation_trace=float(np.trace(rotation)),
    )


def evaluate_registration_global(
    source_points: np.ndarray,
    target_points: np.ndarray,
    transform: np.ndarray,
    *,
    max_correspondence_distance_mm: float = 5.0,
    evaluation_sample: int = 8000,
    top_down_registration: bool = TOP_DOWN_REGISTRATION,
    top_layer_grid_mm: float = TOP_DOWN_LAYER_GRID_MM,
    top_layer_z_band_mm: float = TOP_DOWN_LAYER_Z_BAND_MM,
) -> tuple[float, float]:
    """Return (fraction of source points within threshold, rmse_mm over inliers)."""
    source = _validated_points(source_points, "source_points")
    target = _validated_points(target_points, "target_points")
    if top_down_registration:
        target = _top_down_target_eval_points(
            target,
            grid_mm=top_layer_grid_mm,
            z_band_mm=top_layer_z_band_mm,
        )
    if source.shape[0] > evaluation_sample:
        indices = np.linspace(0, source.shape[0] - 1, evaluation_sample, dtype=int)
        source = source[indices]

    transformed = _apply_transform(source, transform)
    target_cloud = points_to_open3d_cloud(target)
    tree = o3d.geometry.KDTreeFlann(target_cloud)
    distances: list[float] = []
    for point in transformed:
        _, _, dist2 = tree.search_knn_vector_3d(point, 1)
        if dist2:
            distances.append(float(dist2[0]))

    if not distances:
        return 0.0, float("inf")

    dist = np.sqrt(np.asarray(distances, dtype=float))
    threshold = float(max_correspondence_distance_mm)
    inliers = dist <= threshold
    global_fitness = float(np.mean(inliers))
    if inliers.any():
        global_rmse = float(np.sqrt(np.mean(np.square(dist[inliers]))))
    else:
        global_rmse = float(np.mean(dist))
    return global_fitness, global_rmse


def _seed_candidates(
    source_points: np.ndarray,
    target_points: np.ndarray,
    initial_transform: np.ndarray,
    model_scale_mm: float,
) -> list[tuple[np.ndarray, str]]:
    candidates: list[tuple[np.ndarray, str]] = [(np.asarray(initial_transform, dtype=float), "init")]
    seeded = _centroid_seed(source_points, target_points, initial_transform)
    centroid_delta = float(np.linalg.norm(seeded[:3, 3] - np.asarray(initial_transform, dtype=float)[:3, 3]))
    if _is_identity_transform(initial_transform) or centroid_delta <= max(model_scale_mm * 0.12, 8.0):
        candidates.append((seeded, "centroid_seed"))
    return candidates


def _centroid_transform(source_points: np.ndarray, target_points: np.ndarray) -> np.ndarray:
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = target_points.mean(axis=0) - source_points.mean(axis=0)
    return transform


def _model_scale_mm(source_points: np.ndarray, target_points: np.ndarray) -> float:
    source_extent = np.ptp(source_points, axis=0)
    target_extent = np.ptp(target_points, axis=0)
    return max(float(np.linalg.norm(source_extent)), float(np.linalg.norm(target_extent)), 1.0)


def _evaluation_distance_mm(model_scale_mm: float) -> float:
    return float(np.clip(model_scale_mm * 0.025, 3.0, 8.0))


def _icp_distance_schedule(model_scale_mm: float, finest_distance_mm: float) -> list[float]:
    values = [
        max(model_scale_mm * 0.12, finest_distance_mm * 2.5, 8.0),
        max(model_scale_mm * 0.06, finest_distance_mm * 1.6, 5.0),
        max(model_scale_mm * 0.03, finest_distance_mm, 3.0),
        max(finest_distance_mm, 2.0),
    ]
    return sorted({float(v) for v in values}, reverse=True)


def _icp_voxel_for_distance(distance_mm: float) -> float:
    return max(float(distance_mm) * 0.35, 0.4)


def _downsample_cloud_for_icp(
    points: np.ndarray,
    voxel_mm: float,
    *,
    need_normals: bool,
) -> o3d.geometry.PointCloud:
    cloud = points_to_open3d_cloud(points)
    if voxel_mm > 0.0:
        cloud = cloud.voxel_down_sample(float(voxel_mm))
    if len(cloud.points) > 300:
        try:
            cloud, keep = cloud.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.2)
            if len(keep) == 0:
                cloud = points_to_open3d_cloud(points)
        except RuntimeError:
            pass
    if need_normals and len(cloud.points) >= 8:
        _estimate_normals(cloud, max(float(voxel_mm) * 2.0, 1.0))
    return cloud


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


def _feature_registration_candidates(
    source_down: o3d.geometry.PointCloud,
    target_down: o3d.geometry.PointCloud,
    source_fpfh: o3d.pipelines.registration.Feature,
    target_fpfh: o3d.pipelines.registration.Feature,
    distance_mm: float,
    *,
    ransac_iterations: int,
    ransac_confidence_checks: int,
) -> list[tuple[np.ndarray, str]]:
    candidates: list[tuple[np.ndarray, str]] = []
    try:
        fgr = o3d.pipelines.registration.registration_fgr_based_on_feature_matching(
            source_down,
            target_down,
            source_fpfh,
            target_fpfh,
            o3d.pipelines.registration.FastGlobalRegistrationOption(
                maximum_correspondence_distance=max(float(distance_mm) * 0.75, 1.0),
            ),
        )
        transform = np.asarray(fgr.transformation, dtype=float)
        if validate_rigid_transform(transform):
            candidates.append((transform, "fgr"))
    except Exception:
        pass

    try:
        ransac = o3d.pipelines.registration.registration_ransac_based_on_feature_matching(
            source_down,
            target_down,
            source_fpfh,
            target_fpfh,
            True,
            float(distance_mm),
            o3d.pipelines.registration.TransformationEstimationPointToPoint(False),
            4,
            [
                o3d.pipelines.registration.CorrespondenceCheckerBasedOnDistance(float(distance_mm)),
                o3d.pipelines.registration.CorrespondenceCheckerBasedOnEdgeLength(0.85),
            ],
            o3d.pipelines.registration.RANSACConvergenceCriteria(
                int(ransac_iterations),
                int(ransac_confidence_checks),
            ),
        )
        transform = np.asarray(ransac.transformation, dtype=float)
        if validate_rigid_transform(transform):
            candidates.append((transform, "ransac"))
    except Exception:
        pass
    return candidates


def _is_better_registration(
    fitness: float,
    rmse: float,
    best_fitness: float,
    best_rmse: float,
    up_alignment: float = 0.0,
    best_up_alignment: float = 0.0,
    rotation_trace: float = 3.0,
    best_rotation_trace: float = 3.0,
) -> bool:
    if fitness > best_fitness + 0.03:
        return True
    if fitness + 0.03 < best_fitness:
        return False
    if up_alignment > best_up_alignment + 0.08:
        return True
    if up_alignment + 0.08 < best_up_alignment:
        return False
    if fitness > best_fitness + 1e-6:
        return True
    if fitness + 1e-6 < best_fitness:
        return False
    if rmse < best_rmse - 1e-6:
        return True
    if abs(rmse - best_rmse) <= 1e-6 and rotation_trace > best_rotation_trace + 0.1:
        return True
    return False


def _up_alignment_score(
    source_points: np.ndarray,
    target_points: np.ndarray,
    transform: np.ndarray,
) -> float:
    """How well STL +Z (CAD up) matches top-down visibility in the camera frame."""
    rotation = np.asarray(transform, dtype=float)[:3, :3]
    source_up = rotation @ np.array([0.0, 0.0, 1.0], dtype=float)
    source_norm = float(np.linalg.norm(source_up))
    if source_norm <= 1e-9:
        return 0.0
    source_up /= source_norm
    if TOP_DOWN_REGISTRATION:
        # CAD +Z should point toward the camera (-Z) for a top-down capture.
        top_down = float(np.clip(-source_up[2], 0.0, 1.0))
        target_up = _estimate_visible_up_axis(target_points)
        return max(top_down, float(abs(np.dot(source_up, target_up))) * 0.85)
    target_up = _estimate_up_axis(target_points)
    return float(abs(np.dot(source_up, target_up)))


def _estimate_visible_up_axis(points: np.ndarray) -> np.ndarray:
    from registration_app.services.point_cloud_filter import extract_top_visible_layer

    top = extract_top_visible_layer(
        points,
        grid_mm=TOP_DOWN_LAYER_GRID_MM,
        z_band_mm=TOP_DOWN_LAYER_Z_BAND_MM,
    )
    return _estimate_up_axis(top if top.shape[0] >= 8 else points)


def _prepare_registration_points(
    source_points: np.ndarray,
    target_points: np.ndarray,
    *,
    source_config: PointCloudFilterConfig = DEFAULT_FILTER_CONFIG,
    target_config: PointCloudFilterConfig = TARGET_FILTER_CONFIG,
    top_down_registration: bool = TOP_DOWN_REGISTRATION,
    top_layer_grid_mm: float = TOP_DOWN_LAYER_GRID_MM,
    top_layer_z_band_mm: float = TOP_DOWN_LAYER_Z_BAND_MM,
) -> tuple[np.ndarray, np.ndarray]:
    source = filter_registration_points(_validated_points(source_points, "source_points"), source_config)
    effective_target_config = target_config
    if top_down_registration:
        effective_target_config = PointCloudFilterConfig(
            voxel_size_mm=target_config.voxel_size_mm,
            nb_neighbors=target_config.nb_neighbors,
            std_ratio=target_config.std_ratio,
            max_points=target_config.max_points,
            remove_dominant_plane=target_config.remove_dominant_plane,
            plane_distance_mm=target_config.plane_distance_mm,
            min_plane_points=target_config.min_plane_points,
            max_plane_removal_ratio=target_config.max_plane_removal_ratio,
            extract_top_visible_layer=True,
            top_layer_grid_mm=top_layer_grid_mm,
            top_layer_z_band_mm=top_layer_z_band_mm,
            filter_camera_facing_normals=target_config.filter_camera_facing_normals,
            camera_facing_normal_z_max=target_config.camera_facing_normal_z_max,
        )
    target = filter_registration_points(_validated_points(target_points, "target_points"), effective_target_config)
    return source, target


def _top_down_target_eval_points(
    target_points: np.ndarray,
    *,
    grid_mm: float,
    z_band_mm: float,
) -> np.ndarray:
    from registration_app.services.point_cloud_filter import extract_top_visible_layer, looks_like_top_down_scan

    if not looks_like_top_down_scan(target_points):
        return target_points
    top = extract_top_visible_layer(
        target_points,
        grid_mm=grid_mm,
        z_band_mm=z_band_mm,
    )
    return top if top.shape[0] >= 8 else target_points


def _estimate_up_axis(points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=float)
    centered = pts - pts.mean(axis=0)
    if centered.shape[0] < 3:
        return np.array([0.0, 0.0, 1.0], dtype=float)
    _, _, vh = np.linalg.svd(centered, full_matrices=False)
    up = vh[2, :]
    norm = float(np.linalg.norm(up))
    if norm <= 1e-9:
        return np.array([0.0, 0.0, 1.0], dtype=float)
    return up / norm


def _validated_points(points: np.ndarray, name: str = "points") -> np.ndarray:
    arr = filter_finite_points(points)
    if arr.shape[0] == 0:
        raise ValueError(f"{name} must have shape (N, 3) and not be empty.")
    return arr


def _apply_transform(points: np.ndarray, transform: np.ndarray) -> np.ndarray:
    homogeneous = np.column_stack((points, np.ones(points.shape[0], dtype=float)))
    return (np.asarray(transform, dtype=float) @ homogeneous.T).T[:, :3]


def _local_roi_points(
    source_points: np.ndarray,
    target_points: np.ndarray,
    transform: np.ndarray,
    roi_distance_mm: float,
) -> tuple[np.ndarray, np.ndarray]:
    distance = max(float(roi_distance_mm), 0.5)
    transformed_source = _apply_transform(source_points, transform)
    source_cloud = points_to_open3d_cloud(transformed_source)
    target_cloud = points_to_open3d_cloud(target_points)
    source_tree = o3d.geometry.KDTreeFlann(source_cloud)
    target_tree = o3d.geometry.KDTreeFlann(target_cloud)

    target_keep: list[int] = []
    for index, point in enumerate(target_points):
        _, _, dist2 = source_tree.search_knn_vector_3d(point, 1)
        if dist2 and float(dist2[0]) <= distance * distance:
            target_keep.append(index)

    source_keep: list[int] = []
    for index, point in enumerate(transformed_source):
        _, _, dist2 = target_tree.search_knn_vector_3d(point, 1)
        if dist2 and float(dist2[0]) <= distance * distance:
            source_keep.append(index)

    if len(source_keep) < 8:
        source_keep = list(range(source_points.shape[0]))
    if len(target_keep) < 8:
        target_keep = list(range(target_points.shape[0]))
    return source_points[np.asarray(source_keep, dtype=int)], target_points[np.asarray(target_keep, dtype=int)]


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


def _run_icp_step(
    source: o3d.geometry.PointCloud,
    target: o3d.geometry.PointCloud,
    current: np.ndarray,
    *,
    distance_mm: float,
    model_scale: float,
    estimation: object,
    max_iteration: int,
) -> object | None:
    try:
        result = o3d.pipelines.registration.registration_icp(
            source=source,
            target=target,
            max_correspondence_distance=float(distance_mm),
            init=current,
            estimation_method=estimation,
            criteria=o3d.pipelines.registration.ICPConvergenceCriteria(
                max_iteration=max(int(max_iteration), 1),
            ),
        )
    except Exception:
        return None
    candidate = np.asarray(result.transformation, dtype=float)
    if not validate_rigid_transform(candidate):
        return None
    if not _is_plausible_icp_update(current, candidate, model_scale=model_scale, distance_mm=distance_mm):
        return None
    return result


def _is_plausible_icp_update(
    previous: np.ndarray,
    candidate: np.ndarray,
    *,
    model_scale: float,
    distance_mm: float,
) -> bool:
    delta = np.linalg.inv(np.asarray(previous, dtype=float)) @ np.asarray(candidate, dtype=float)
    translation_delta = float(np.linalg.norm(delta[:3, 3]))
    max_delta = max(float(model_scale) * 0.35, float(distance_mm) * 4.0, 12.0)
    if translation_delta > max_delta:
        return False
    rotation_trace = float(np.trace(delta[:3, :3]))
    rotation_trace = float(np.clip((rotation_trace - 1.0) * 0.5, -1.0, 1.0))
    angle_rad = float(np.arccos(rotation_trace))
    return angle_rad <= np.deg2rad(35.0)


def _is_plausible_anchor_drift(
    anchor: np.ndarray,
    candidate: np.ndarray,
    *,
    model_scale: float,
    finest_distance_mm: float,
) -> bool:
    delta = np.linalg.inv(np.asarray(anchor, dtype=float)) @ np.asarray(candidate, dtype=float)
    translation_delta = float(np.linalg.norm(delta[:3, 3]))
    max_translation = max(float(model_scale) * 0.12, float(finest_distance_mm) * 0.5, 4.0)
    if translation_delta > max_translation:
        return False
    rotation_trace = float(np.trace(delta[:3, :3]))
    rotation_trace = float(np.clip((rotation_trace - 1.0) * 0.5, -1.0, 1.0))
    angle_rad = float(np.arccos(rotation_trace))
    return angle_rad <= np.deg2rad(8.0)


def _is_identity_transform(matrix: np.ndarray) -> bool:
    return bool(np.allclose(np.asarray(matrix, dtype=float), np.eye(4), atol=1e-6))
