from __future__ import annotations

from welding_app.backend.simulation.weld_collision_filter import (
    contact_involves_moving_body,
    format_contact_pair,
    is_robot_fixture_contact,
    is_scene_floor_contact,
    normalize_contact_pair,
)


def test_contact_filter_ignores_static_scene_contact() -> None:
    assert not contact_involves_moving_body(10, 11, moving_body_ids={1, 2, 3})


def test_contact_filter_accepts_robot_contact() -> None:
    assert contact_involves_moving_body(2, 11, moving_body_ids={1, 2, 3})


def test_normalize_contact_pair_is_order_independent() -> None:
    assert normalize_contact_pair(9, 2) == normalize_contact_pair(2, 9)


def test_format_contact_pair_includes_body_and_geom_names() -> None:
    assert (
        format_contact_pair(
            body1_name="Link_6",
            geom1_name="tool_camera_collision",
            body2_name="Link_4",
            geom2_name="link4_collision",
            distance=-0.0012,
        )
        == "Link_6:tool_camera_collision <-> Link_4:link4_collision, dist=-1.20mm"
    )


def test_robot_fixture_contact_ignores_base_floor_and_base_stack() -> None:
    assert is_robot_fixture_contact(body1_name="world", body2_name="Link_1")
    assert is_robot_fixture_contact(body1_name="Link_1", body2_name="base_link")


def test_robot_fixture_contact_keeps_tool_and_workpiece_collisions() -> None:
    assert not is_robot_fixture_contact(body1_name="world", body2_name="Link_6")
    assert not is_robot_fixture_contact(body1_name="Link_1", body2_name="registered_workpiece")
    assert not is_robot_fixture_contact(body1_name="Link_6", body2_name="registered_workpiece")


def test_scene_floor_contact_ignores_injected_visual_floor() -> None:
    assert is_scene_floor_contact(
        body1_name="world",
        geom1_name="floor",
        body2_name="Link_4",
        geom2_name="geom10",
    )
    assert is_scene_floor_contact(
        body1_name="Link_2",
        geom1_name="geom6",
        body2_name="world",
        geom2_name="floor",
    )


def test_scene_floor_contact_does_not_hide_workpiece_collisions() -> None:
    assert not is_scene_floor_contact(
        body1_name="Link_6",
        geom1_name="tool_torch_collision",
        body2_name="registered_workpiece",
        geom2_name="registered_workpiece_geom",
    )
