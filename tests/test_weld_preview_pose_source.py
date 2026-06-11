from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_pose import WeldPoseGuide
from welding_app.backend.simulation.weld_preview_pose_source import (
    iter_weld_preview_pose_attempts,
    resolve_weld_preview_pose_guide,
)


def _fillet_cloud() -> np.ndarray:
    x = np.linspace(0.0, 0.10, 36)
    y = np.linspace(0.004, 0.030, 12)
    z = np.linspace(0.004, 0.030, 12)
    return np.vstack(
        [
            np.array([[xi, yi, 0.0] for xi in x for yi in y], dtype=np.float64),
            np.array([[xi, 0.0, zi] for xi in x for zi in z], dtype=np.float64),
        ]
    )


def test_preview_pose_source_prefers_current_point_cloud_roi_over_sidecar() -> None:
    sidecar = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
        travel_angle_deg=5.0,
    )
    line = np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64)

    result = resolve_weld_preview_pose_guide(
        line_m=line,
        sidecar_pose_guide=sidecar,
        point_cloud_m=_fillet_cloud(),
        travel_angle_deg=30.0,
    )

    assert result.pose_guide is not None
    assert result.source == "point-cloud-roi"
    assert result.error == ""
    assert result.pose_guide.travel_angle_deg == 30.0
    normals = [result.pose_guide.normal_a_m, result.pose_guide.normal_b_m]
    assert any(abs(float(np.dot(n, [0.0, 1.0, 0.0]))) > 0.98 for n in normals)
    assert any(abs(float(np.dot(n, [0.0, 0.0, 1.0]))) > 0.98 for n in normals)


def test_preview_pose_source_falls_back_to_sidecar_when_cloud_roi_is_insufficient() -> None:
    sidecar = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
    )
    line = np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64)

    result = resolve_weld_preview_pose_guide(
        line_m=line,
        sidecar_pose_guide=sidecar,
        point_cloud_m=np.array([[1.0, 1.0, 1.0]], dtype=np.float64),
    )

    assert result.pose_guide is sidecar
    assert result.source == "sidecar"
    assert "点云" in result.warning
    assert result.error == ""


def test_preview_pose_source_reports_error_without_cloud_or_sidecar() -> None:
    line = np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64)

    result = resolve_weld_preview_pose_guide(
        line_m=line,
        sidecar_pose_guide=None,
        point_cloud_m=None,
    )

    assert result.pose_guide is None
    assert result.source == "none"
    assert "缺少" in result.error


def test_preview_pose_attempts_try_point_cloud_then_sidecar() -> None:
    sidecar = WeldPoseGuide(
        tangent_axis="x",
        bisector_m=np.array([0.0, 0.0, 1.0], dtype=np.float64),
    )
    line = np.array([[0.0, 0.0, 0.0], [0.10, 0.0, 0.0]], dtype=np.float64)

    attempts = list(
        iter_weld_preview_pose_attempts(
            line_m=line,
            sidecar_pose_guide=sidecar,
            point_cloud_m=_fillet_cloud(),
            travel_angle_deg=30.0,
        )
    )

    assert [attempt.source for attempt in attempts] == ["point-cloud-roi", "sidecar"]
    assert attempts[0].pose_guide is not None
    assert attempts[1].pose_guide is sidecar
