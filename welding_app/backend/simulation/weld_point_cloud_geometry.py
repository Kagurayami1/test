from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from welding_app.backend.simulation.weld_pose import WeldPoseGuide


@dataclass(frozen=True)
class PointCloudWeldGeometry:
    success: bool
    pose_guide: WeldPoseGuide | None = None
    roi_point_count: int = 0
    plane_a_point_count: int = 0
    plane_b_point_count: int = 0
    error: str = ""


def extract_points_near_weld_line(
    points_m: np.ndarray,
    weld_line_m: np.ndarray,
    *,
    radius_m: float = 0.04,
    margin_m: float = 0.02,
) -> np.ndarray:
    points = np.asarray(points_m, dtype=np.float64)
    line = np.asarray(weld_line_m, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) == 0:
        return np.empty((0, 3), dtype=np.float64)
    if line.ndim != 2 or line.shape[1] != 3 or len(line) < 2:
        return np.empty((0, 3), dtype=np.float64)

    start = line[0]
    end = line[-1]
    direction = end - start
    length_sq = float(np.dot(direction, direction))
    if length_sq <= 1e-12:
        return np.empty((0, 3), dtype=np.float64)

    rel = points - start
    t = (rel @ direction) / length_sq
    closest = start + np.clip(t, 0.0, 1.0)[:, None] * direction
    distances = np.linalg.norm(points - closest, axis=1)
    length = float(np.sqrt(length_sq))
    along_m = t * length
    mask = (
        np.isfinite(points).all(axis=1)
        & (distances <= float(radius_m))
        & (along_m >= -float(margin_m))
        & (along_m <= length + float(margin_m))
    )
    return points[mask].copy()


def analyze_weld_geometry_from_point_cloud(
    points_m: np.ndarray,
    weld_line_m: np.ndarray,
    *,
    roi_radius_m: float = 0.04,
    roi_margin_m: float = 0.02,
    plane_distance_m: float = 0.002,
    min_roi_points: int = 80,
    min_plane_points: int = 30,
    ransac_iterations: int = 180,
    tangent_axis: str = "x",
    travel_angle_deg: float = 0.0,
    random_seed: int = 0,
) -> PointCloudWeldGeometry:
    line = np.asarray(weld_line_m, dtype=np.float64)
    if line.ndim != 2 or line.shape[1] != 3 or len(line) < 2:
        return PointCloudWeldGeometry(False, error="焊缝线点不足，无法分析点云局部几何。")

    roi = extract_points_near_weld_line(
        points_m,
        line,
        radius_m=roi_radius_m,
        margin_m=roi_margin_m,
    )
    if len(roi) < int(min_roi_points):
        return PointCloudWeldGeometry(
            False,
            roi_point_count=int(len(roi)),
            error=f"焊缝点云 ROI 点数不足：{len(roi)}/{int(min_roi_points)}。",
        )

    first = _fit_dominant_plane(
        roi,
        distance_m=plane_distance_m,
        iterations=ransac_iterations,
        random_seed=random_seed,
    )
    if first is None or len(first.inlier_indices) < int(min_plane_points):
        return PointCloudWeldGeometry(
            False,
            roi_point_count=int(len(roi)),
            error="焊缝点云 ROI 无法拟合第一块板面。",
        )

    remaining = np.delete(roi, first.inlier_indices, axis=0)
    second = _fit_dominant_plane(
        remaining,
        distance_m=plane_distance_m,
        iterations=ransac_iterations,
        random_seed=random_seed + 1,
    )
    if second is None or len(second.inlier_indices) < int(min_plane_points):
        return PointCloudWeldGeometry(
            False,
            roi_point_count=int(len(roi)),
            plane_a_point_count=int(len(first.inlier_indices)),
            error="焊缝点云 ROI 无法拟合第二块板面。",
        )

    seam_center = np.mean(line[[0, -1]], axis=0)
    normal_a = _orient_plane_normal(first.normal, first.centroid, seam_center)
    normal_b = _orient_plane_normal(second.normal, second.centroid, seam_center)
    if float(np.dot(normal_a, normal_b)) < -0.2:
        normal_b = -normal_b
    bisector = _unit(normal_a + normal_b)
    if bisector is None:
        return PointCloudWeldGeometry(
            False,
            roi_point_count=int(len(roi)),
            plane_a_point_count=int(len(first.inlier_indices)),
            plane_b_point_count=int(len(second.inlier_indices)),
            error="两块板面法向退化，无法生成角平分姿态。",
        )

    guide = WeldPoseGuide(
        tangent_axis=tangent_axis,
        normal_a_m=normal_a,
        normal_b_m=normal_b,
        bisector_m=bisector,
        travel_angle_deg=travel_angle_deg,
    )
    return PointCloudWeldGeometry(
        True,
        pose_guide=guide,
        roi_point_count=int(len(roi)),
        plane_a_point_count=int(len(first.inlier_indices)),
        plane_b_point_count=int(len(second.inlier_indices)),
    )


@dataclass(frozen=True)
class _PlaneFit:
    normal: np.ndarray
    centroid: np.ndarray
    inlier_indices: np.ndarray


def _fit_dominant_plane(
    points: np.ndarray,
    *,
    distance_m: float,
    iterations: int,
    random_seed: int,
) -> _PlaneFit | None:
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 3:
        return None
    rng = np.random.default_rng(int(random_seed))
    best_indices: np.ndarray | None = None
    best_normal: np.ndarray | None = None
    for _ in range(max(int(iterations), 1)):
        sample_indices = rng.choice(len(pts), size=3, replace=False)
        normal = _normal_from_three_points(pts[sample_indices])
        if normal is None:
            continue
        origin = pts[sample_indices[0]]
        distances = np.abs((pts - origin) @ normal)
        indices = np.flatnonzero(distances <= float(distance_m))
        if best_indices is None or len(indices) > len(best_indices):
            best_indices = indices
            best_normal = normal
    if best_indices is None or best_normal is None or len(best_indices) < 3:
        return None
    inliers = pts[best_indices]
    centroid = np.mean(inliers, axis=0)
    normal = _plane_normal_pca(inliers)
    if normal is None:
        normal = best_normal
    return _PlaneFit(normal=normal, centroid=centroid, inlier_indices=best_indices)


def _normal_from_three_points(points: np.ndarray) -> np.ndarray | None:
    a, b, c = np.asarray(points, dtype=np.float64).reshape(3, 3)
    return _unit(np.cross(b - a, c - a))


def _plane_normal_pca(points: np.ndarray) -> np.ndarray | None:
    pts = np.asarray(points, dtype=np.float64)
    centered = pts - np.mean(pts, axis=0)
    try:
        _, _, vh = np.linalg.svd(centered, full_matrices=False)
    except np.linalg.LinAlgError:
        return None
    return _unit(vh[-1])


def _orient_plane_normal(
    normal: np.ndarray,
    plane_centroid: np.ndarray,
    seam_center: np.ndarray,
) -> np.ndarray:
    n = _unit(normal)
    if n is None:
        return np.array([0.0, 0.0, 1.0], dtype=np.float64)
    side = np.asarray(plane_centroid, dtype=np.float64) - np.asarray(seam_center, dtype=np.float64)
    if float(np.dot(n, side)) < 0.0:
        n = -n
    return n


def _unit(vector: np.ndarray) -> np.ndarray | None:
    arr = np.asarray(vector, dtype=np.float64).reshape(3)
    norm = float(np.linalg.norm(arr))
    if not np.isfinite(norm) or norm <= 1e-12:
        return None
    return arr / norm
