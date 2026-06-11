from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WeldPathRuntimeConfig:
    """Runtime parameters for one weld preview in the MuJoCo scene."""

    weld_spacing_m: float = 0.003
    max_weld_points: int = 120
    approach_offset_m: float = 0.05
    tcp_clearance_m: float = 0.010
    tcp_clearance_extra_offsets_m: tuple[float, ...] = (
        0.0,
        0.004,
        0.008,
        0.012,
        0.016,
        0.020,
        0.030,
    )
    approach_retreat_extra_offsets_m: tuple[float, ...] = (
        0.0,
        0.02,
        0.04,
        0.06,
        0.08,
        0.12,
    )
    tangent_tilt_degrees: tuple[float, ...] = (
        8.0,
        -8.0,
        15.0,
        -15.0,
    )
    tool_roll_degrees: tuple[float, ...] = ()
