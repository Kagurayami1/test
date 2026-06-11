from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import numpy as np

from welding_app.backend.simulation.weld_point_cloud_geometry import (
    analyze_weld_geometry_from_point_cloud,
)
from welding_app.backend.simulation.weld_pose import WeldPoseGuide


@dataclass(frozen=True)
class WeldPreviewPoseGuideResult:
    pose_guide: WeldPoseGuide | None
    source: str
    warning: str = ""
    error: str = ""


def resolve_weld_preview_pose_guide(
    *,
    line_m: np.ndarray,
    sidecar_pose_guide: WeldPoseGuide | None,
    point_cloud_m: np.ndarray | None,
    tangent_axis: str = "x",
    travel_angle_deg: float = 45.0,
) -> WeldPreviewPoseGuideResult:
    """Choose the weld pose guide for one preview run.

    The preferred source is the current registered/captured point cloud near
    the selected weld. The sidecar guide from `.welds.json` remains a fallback
    so the simulation still works when no point cloud is available.
    """
    if point_cloud_m is not None:
        geometry = analyze_weld_geometry_from_point_cloud(
            point_cloud_m,
            line_m,
            tangent_axis=tangent_axis,
            travel_angle_deg=travel_angle_deg,
        )
        if geometry.success and geometry.pose_guide is not None:
            return WeldPreviewPoseGuideResult(
                pose_guide=geometry.pose_guide,
                source="point-cloud-roi",
            )
        if sidecar_pose_guide is not None:
            return WeldPreviewPoseGuideResult(
                pose_guide=sidecar_pose_guide,
                source="sidecar",
                warning=f"点云局部姿态计算失败，已回退到焊缝文件姿态：{geometry.error}",
            )
        return WeldPreviewPoseGuideResult(
            pose_guide=None,
            source="none",
            error=f"点云局部姿态计算失败，且缺少焊缝文件姿态：{geometry.error}",
        )

    if sidecar_pose_guide is not None:
        return WeldPreviewPoseGuideResult(
            pose_guide=sidecar_pose_guide,
            source="sidecar",
        )

    return WeldPreviewPoseGuideResult(
        pose_guide=None,
        source="none",
        error="缺少当前点云和焊缝文件姿态，无法生成焊接姿态。",
    )


def iter_weld_preview_pose_attempts(
    *,
    line_m: np.ndarray,
    sidecar_pose_guide: WeldPoseGuide | None,
    point_cloud_m: np.ndarray | None,
    tangent_axis: str = "x",
    travel_angle_deg: float = 45.0,
) -> Iterator[WeldPreviewPoseGuideResult]:
    """Yield planning pose attempts in priority order."""
    primary = resolve_weld_preview_pose_guide(
        line_m=line_m,
        sidecar_pose_guide=sidecar_pose_guide,
        point_cloud_m=point_cloud_m,
        tangent_axis=tangent_axis,
        travel_angle_deg=travel_angle_deg,
    )
    if primary.pose_guide is not None:
        yield primary
    elif primary.error:
        yield primary

    if (
        primary.source == "point-cloud-roi"
        and sidecar_pose_guide is not None
        and primary.pose_guide is not sidecar_pose_guide
    ):
        yield WeldPreviewPoseGuideResult(
            pose_guide=sidecar_pose_guide,
            source="sidecar",
            warning="点云姿态规划失败时将回退到焊缝文件姿态。",
        )
