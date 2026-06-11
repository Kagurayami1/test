from __future__ import annotations

from dataclasses import dataclass

from .weld_collision_filter import (
    is_robot_fixture_contact,
    is_scene_floor_contact,
)


@dataclass(frozen=True)
class WeldContactInfo:
    body1_name: str
    geom1_name: str
    body2_name: str
    geom2_name: str
    distance_m: float


@dataclass(frozen=True)
class WeldCollisionDecision:
    blocks_motion: bool
    category: str
    reason: str


_WORKPIECE_BODY_NAMES = {"registered_workpiece"}
_TOOL_BODY_GEOM_NAMES = {
    "tool_camera_collision",
    "tool_mount_collision",
    "tool_torch_collision",
}
_TOOL_TIP_GEOM_NAMES = {
    "tool_tip_collision",
    "tool_tcp_collision",
    "weld_tip_collision",
}


def _names(info: WeldContactInfo) -> tuple[set[str], set[str]]:
    return {info.body1_name, info.body2_name}, {info.geom1_name, info.geom2_name}


def _has_workpiece(info: WeldContactInfo) -> bool:
    body_names, geom_names = _names(info)
    return bool(body_names & _WORKPIECE_BODY_NAMES) or any(
        "workpiece" in name for name in geom_names
    )


def _has_tool_body(info: WeldContactInfo) -> bool:
    _, geom_names = _names(info)
    return bool(geom_names & _TOOL_BODY_GEOM_NAMES)


def _has_tool_tip(info: WeldContactInfo) -> bool:
    _, geom_names = _names(info)
    return bool(geom_names & _TOOL_TIP_GEOM_NAMES)


def classify_weld_contact(
    info: WeldContactInfo,
    *,
    allow_tool_tip_workpiece: bool = False,
    tool_tip_allowance_m: float = 0.0,
) -> WeldCollisionDecision:
    if is_scene_floor_contact(
        body1_name=info.body1_name,
        geom1_name=info.geom1_name,
        body2_name=info.body2_name,
        geom2_name=info.geom2_name,
    ):
        return WeldCollisionDecision(False, "ignored_scene", "scene floor contact")

    if is_robot_fixture_contact(
        body1_name=info.body1_name,
        body2_name=info.body2_name,
    ):
        return WeldCollisionDecision(False, "ignored_fixture", "static base fixture contact")

    if _has_workpiece(info) and _has_tool_tip(info):
        if allow_tool_tip_workpiece and info.distance_m >= -abs(float(tool_tip_allowance_m)):
            return WeldCollisionDecision(False, "allowed_tool_tip", "tool tip is inside weld allowance")
        return WeldCollisionDecision(True, "tool_tip_too_deep", "tool tip exceeds weld allowance")

    if _has_workpiece(info) and _has_tool_body(info):
        return WeldCollisionDecision(True, "tool_body_workpiece", "tool body touches workpiece")

    if _has_workpiece(info):
        return WeldCollisionDecision(True, "robot_body_workpiece", "robot body touches workpiece")

    return WeldCollisionDecision(True, "moving_body_contact", "moving body contact")
