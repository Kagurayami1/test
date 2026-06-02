from __future__ import annotations

import numpy as np

from registration_app.services.point_cloud_filter import PointCloudFilterConfig, filter_registration_points


def test_filter_registration_points_removes_far_outlier() -> None:
    cluster = np.array(
        [
            [0.0, 0.0, 0.0],
            [0.1, 0.0, 0.0],
            [0.0, 0.1, 0.0],
            [0.0, 0.0, 0.1],
            [0.1, 0.1, 0.0],
            [0.0, 0.1, 0.1],
            [0.1, 0.0, 0.1],
            [0.1, 0.1, 0.1],
        ],
        dtype=float,
    )
    points = np.vstack((cluster, [[1000.0, 1000.0, 1000.0]]))

    filtered = filter_registration_points(
        points,
        PointCloudFilterConfig(voxel_size_mm=0.0, nb_neighbors=4, std_ratio=1.0),
    )

    assert filtered.shape[0] == cluster.shape[0]
    assert np.max(np.linalg.norm(filtered, axis=1)) < 1.0
