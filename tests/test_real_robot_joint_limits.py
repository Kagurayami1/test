from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.real_robot_joint_limits import merge_sim_and_real_joint_limits


def test_merge_sim_and_real_joint_limits_tightens_jaka_j6_positive_limit() -> None:
    sim_limits = np.radians(
        np.asarray(
            [
                [-180.0, 180.0],
                [-180.0, 180.0],
                [-180.0, 180.0],
                [-180.0, 180.0],
                [-180.0, 180.0],
                [-180.0, 180.0],
            ],
            dtype=np.float64,
        )
    )

    merged = merge_sim_and_real_joint_limits(sim_limits)

    assert np.isclose(np.degrees(merged[5, 0]), -180.0)
    assert np.isclose(np.degrees(merged[5, 1]), 10.0)
    assert np.isclose(np.degrees(merged[1, 0]), -85.0)
    assert np.isclose(np.degrees(merged[3, 0]), -85.0)
