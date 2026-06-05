from __future__ import annotations

import numpy as np


def sample_weld_line(
    line_m: np.ndarray,
    *,
    spacing_m: float = 0.01,
    max_points: int = 40,
) -> np.ndarray:
    """Return evenly spaced points along a weld polyline in simulation meters."""
    points = np.asarray(line_m, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2:
        return np.empty((0, 3), dtype=np.float64)
    if not np.all(np.isfinite(points)):
        return np.empty((0, 3), dtype=np.float64)

    spacing = max(float(spacing_m), 1e-4)
    cap = max(int(max_points), 2)
    segments = points[1:] - points[:-1]
    lengths = np.linalg.norm(segments, axis=1)
    total = float(np.sum(lengths))
    if total <= 1e-9:
        return np.empty((0, 3), dtype=np.float64)

    sample_count = min(cap, max(2, int(np.ceil(total / spacing)) + 1))
    distances = np.linspace(0.0, total, sample_count)
    sampled = np.empty((sample_count, 3), dtype=np.float64)

    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    seg_index = 0
    for idx, distance in enumerate(distances):
        while seg_index < len(lengths) - 1 and distance > cumulative[seg_index + 1]:
            seg_index += 1
        seg_len = lengths[seg_index]
        if seg_len <= 1e-12:
            sampled[idx] = points[seg_index]
            continue
        local = (distance - cumulative[seg_index]) / seg_len
        sampled[idx] = points[seg_index] + np.clip(local, 0.0, 1.0) * segments[seg_index]

    sampled[0] = points[0]
    sampled[-1] = points[-1]
    return sampled
