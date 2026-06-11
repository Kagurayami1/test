from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_point_cloud_geometry import (
    analyze_weld_geometry_from_point_cloud,
    extract_points_near_weld_line,
)


def test_extract_points_near_weld_line_uses_cylindrical_roi() -> None:
    line = np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64)
    points = np.array(
        [
            [0.05, 0.005, 0.0],
            [0.05, 0.0, 0.006],
            [0.05, 0.030, 0.0],
            [0.20, 0.0, 0.0],
        ],
        dtype=np.float64,
    )

    roi = extract_points_near_weld_line(points, line, radius_m=0.01, margin_m=0.0)

    assert len(roi) == 2
    np.testing.assert_allclose(roi, points[:2])


def test_analyze_weld_geometry_from_point_cloud_fits_two_planes_and_pose_guide() -> None:
    x = np.linspace(0.0, 0.10, 30)
    y = np.linspace(0.004, 0.030, 10)
    z = np.linspace(0.004, 0.030, 10)
    base_plate = np.array([[xi, yi, 0.0] for xi in x for yi in y], dtype=np.float64)
    vertical_plate = np.array([[xi, 0.0, zi] for xi in x for zi in z], dtype=np.float64)
    noise = np.array([[0.20, 0.20, 0.20], [-0.10, 0.10, 0.10]], dtype=np.float64)
    points = np.vstack([base_plate, vertical_plate, noise])
    line = np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64)

    result = analyze_weld_geometry_from_point_cloud(
        points,
        line,
        roi_radius_m=0.05,
        plane_distance_m=0.0015,
        min_plane_points=80,
        tangent_axis="x",
        travel_angle_deg=45.0,
        random_seed=2,
    )

    assert result.success, result.error
    assert result.pose_guide is not None
    assert result.roi_point_count >= 500
    assert result.plane_a_point_count >= 250
    assert result.plane_b_point_count >= 250
    assert result.pose_guide.travel_angle_deg == 45.0
    assert result.pose_guide.tangent_axis == "x"

    normals = [result.pose_guide.normal_a_m, result.pose_guide.normal_b_m]
    assert any(abs(float(np.dot(n, [0.0, 1.0, 0.0]))) > 0.98 for n in normals)
    assert any(abs(float(np.dot(n, [0.0, 0.0, 1.0]))) > 0.98 for n in normals)
    bisector = result.pose_guide.bisector_m
    assert bisector is not None
    expected = np.array([0.0, 1.0, 1.0], dtype=np.float64) / np.sqrt(2.0)
    assert abs(float(np.dot(bisector, expected))) > 0.98


def test_analyze_weld_geometry_reports_insufficient_roi_points() -> None:
    result = analyze_weld_geometry_from_point_cloud(
        np.array([[0.0, 0.0, 0.0]], dtype=np.float64),
        np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64),
        min_roi_points=10,
    )

    assert not result.success
    assert "ROI" in result.error
