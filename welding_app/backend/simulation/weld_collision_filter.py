from __future__ import annotations

from collections.abc import Set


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
