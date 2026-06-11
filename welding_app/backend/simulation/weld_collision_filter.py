from __future__ import annotations

from collections.abc import Set

_FIXTURE_BODY_NAMES = {"world", "base_link", "Link_1"}
_ROBOT_BASE_BODY_NAMES = {"base_link", "Link_1"}


def normalize_contact_pair(first: int, second: int) -> tuple[int, int]:
    a = int(first)
    b = int(second)
    return (a, b) if a <= b else (b, a)


def contact_involves_moving_body(
    body1: int,
    body2: int,
    *,
    moving_body_ids: Set[int],
) -> bool:
    return body1 in moving_body_ids or body2 in moving_body_ids


def format_contact_pair(
    *,
    body1_name: str,
    geom1_name: str,
    body2_name: str,
    geom2_name: str,
    distance: float | None = None,
) -> str:
    label = f"{body1_name}:{geom1_name} <-> {body2_name}:{geom2_name}"
    if distance is None:
        return label
    return f"{label}, dist={float(distance) * 1000.0:.2f}mm"


def is_robot_fixture_contact(
    *,
    body1_name: str,
    body2_name: str,
) -> bool:
    """Return True for permanent base/floor contacts that are not weld obstacles."""
    names = {body1_name, body2_name}
    if names <= _ROBOT_BASE_BODY_NAMES:
        return True
    return names <= _FIXTURE_BODY_NAMES and bool(names & _ROBOT_BASE_BODY_NAMES)


def is_scene_floor_contact(
    *,
    body1_name: str,
    geom1_name: str,
    body2_name: str,
    geom2_name: str,
) -> bool:
    """Return True for contacts with the injected visual scene floor."""
    return (
        (body1_name == "world" and geom1_name == "floor")
        or (body2_name == "world" and geom2_name == "floor")
    )
