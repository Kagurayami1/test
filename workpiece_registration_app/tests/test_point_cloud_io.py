from __future__ import annotations

import numpy as np

from registration_app.services.point_cloud_io import filter_finite_points


def test_filter_finite_points_removes_nan_and_inf_rows() -> None:
    points = np.array(
        [
            [0.0, 1.0, 2.0],
            [np.nan, 1.0, 2.0],
            [3.0, np.inf, 4.0],
            [5.0, 6.0, 7.0],
        ],
        dtype=float,
    )

    filtered = filter_finite_points(points)

    np.testing.assert_allclose(filtered, [[0.0, 1.0, 2.0], [5.0, 6.0, 7.0]])
