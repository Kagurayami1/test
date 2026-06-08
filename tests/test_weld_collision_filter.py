from __future__ import annotations

from welding_app.backend.simulation.weld_collision_filter import (
    contact_involves_moving_body,
    normalize_contact_pair,
)


def test_contact_filter_ignores_static_scene_contact() -> None:
    assert not contact_involves_moving_body(10, 11, moving_body_ids={1, 2, 3})


def test_contact_filter_accepts_robot_contact() -> None:
    assert contact_involves_moving_body(2, 11, moving_body_ids={1, 2, 3})


def test_normalize_contact_pair_is_order_independent() -> None:
    assert normalize_contact_pair(9, 2) == normalize_contact_pair(2, 9)
