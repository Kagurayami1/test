from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class RegistrationMetrics:
    coarse_method: str
    fine_method: str
    fitness: float
    rmse_mm: float
    source_point_count: int
    sampled_stl_point_count: int
    duration_ms: int
    global_fitness: float = 0.0
    global_rmse_mm: float = 0.0


@dataclass(frozen=True)
class WorkpiecePoseResult:
    workpiece_id: str
    workpiece_name: str
    stl_path: Path
    transform_4x4: np.ndarray
    metrics: RegistrationMetrics
    frame: str = "camera"
    capture_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float] | None = None
