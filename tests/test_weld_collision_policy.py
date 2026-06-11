from __future__ import annotations

from welding_app.backend.simulation.weld_collision_policy import (
    WeldContactInfo,
    classify_weld_contact,
)


def _contact(
    body1: str,
    geom1: str,
    body2: str,
    geom2: str,
    *,
    distance: float = -0.001,
) -> WeldContactInfo:
    return WeldContactInfo(
        body1_name=body1,
        geom1_name=geom1,
        body2_name=body2,
        geom2_name=geom2,
        distance_m=distance,
    )


def test_policy_ignores_scene_floor_and_base_fixture_contacts() -> None:
    floor = classify_weld_contact(_contact("world", "floor", "Link_3", "geom8"))
    base = classify_weld_contact(_contact("base_link", "geom2", "Link_1", "geom4"))

    assert not floor.blocks_motion
    assert floor.category == "ignored_scene"
    assert not base.blocks_motion
    assert base.category == "ignored_fixture"


def test_policy_blocks_tool_mount_camera_and_torch_body_against_workpiece() -> None:
    for geom in (
        "tool_mount_collision",
        "tool_camera_collision",
        "tool_torch_collision",
    ):
        decision = classify_weld_contact(
            _contact("Link_6", geom, "registered_workpiece", "registered_workpiece_geom")
        )

        assert decision.blocks_motion
        assert decision.category == "tool_body_workpiece"


def test_policy_blocks_robot_body_against_workpiece() -> None:
    decision = classify_weld_contact(
        _contact("Link_4", "geom10", "registered_workpiece", "registered_workpiece_geom")
    )

    assert decision.blocks_motion
    assert decision.category == "robot_body_workpiece"


def test_policy_allows_only_explicit_tool_tip_near_seam() -> None:
    allowed = classify_weld_contact(
        _contact("Link_6", "tool_tip_collision", "registered_workpiece", "registered_workpiece_geom"),
        allow_tool_tip_workpiece=True,
        tool_tip_allowance_m=0.003,
    )
    too_deep = classify_weld_contact(
        _contact(
            "Link_6",
            "tool_tip_collision",
            "registered_workpiece",
            "registered_workpiece_geom",
            distance=-0.006,
        ),
        allow_tool_tip_workpiece=True,
        tool_tip_allowance_m=0.003,
    )

    assert not allowed.blocks_motion
    assert allowed.category == "allowed_tool_tip"
    assert too_deep.blocks_motion
    assert too_deep.category == "tool_tip_too_deep"


def test_policy_blocks_unknown_moving_contacts_by_default() -> None:
    decision = classify_weld_contact(_contact("Link_5", "geom12", "Link_6", "geom14"))

    assert decision.blocks_motion
    assert decision.category == "moving_body_contact"
