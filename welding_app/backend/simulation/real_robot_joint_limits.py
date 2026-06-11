from __future__ import annotations

from typing import Sequence

import numpy as np

from welding_app.config import REAL_ROBOT_JOINT_COMMAND_LIMITS_DEG


def merge_sim_and_real_joint_limits(
    sim_limits_rad: Sequence[Sequence[float]] | np.ndarray,
    *,
    real_limits_deg: Sequence[tuple[float, float]] = REAL_ROBOT_JOINT_COMMAND_LIMITS_DEG,
) -> np.ndarray:
    """Return limits valid for both MuJoCo IK and the real robot controller."""
    sim = np.asarray(sim_limits_rad, dtype=np.float64)
    if sim.ndim != 2 or sim.shape[1] != 2:
        raise ValueError("sim_limits_rad must have shape (n, 2)")
    real = np.radians(np.asarray(real_limits_deg, dtype=np.float64))
    result = sim.copy()
    n = min(result.shape[0], real.shape[0])
    for idx in range(n):
        lo = max(float(result[idx, 0]), float(real[idx, 0]))
        hi = min(float(result[idx, 1]), float(real[idx, 1]))
        if lo > hi:
            raise ValueError(
                f"J{idx + 1} MuJoCo limit and real robot command limit do not overlap"
            )
        result[idx] = (lo, hi)
    return result
