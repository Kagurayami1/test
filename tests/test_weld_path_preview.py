from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_path_preview import sample_weld_line


def test_sample_weld_line_keeps_start_end_and_spacing() -> None:
    line = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.025, 0.0, 0.0],
        ],
        dtype=np.float64,
    )

    sampled = sample_weld_line(line, spacing_m=0.01, max_points=20)

    assert sampled.shape == (4, 3)
    np.testing.assert_allclose(sampled[0], line[0])
    np.testing.assert_allclose(sampled[-1], line[-1])
    np.testing.assert_allclose(sampled[:, 1:], 0.0)


def test_sample_weld_line_rejects_invalid_lines() -> None:
    assert sample_weld_line(np.array([[0.0, 0.0, 0.0]]), spacing_m=0.01).size == 0
    assert sample_weld_line(np.array([[0.0, 0.0, np.nan], [1.0, 0.0, 0.0]])).size == 0
