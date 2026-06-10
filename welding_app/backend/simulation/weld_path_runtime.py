from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WeldPathRuntimeConfig:
    """Runtime parameters for one weld preview in the MuJoCo scene."""

    weld_spacing_m: float = 0.01
    max_weld_points: int = 36
    approach_offset_m: float = 0.05
    tcp_clearance_m: float = 0.002

