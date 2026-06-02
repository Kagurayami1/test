from __future__ import annotations

import numpy as np

from registration_app.services.point_cloud_filter import (
    PointCloudFilterConfig,
    extract_top_visible_layer,
    filter_registration_points,
)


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


def test_extract_top_visible_layer_keeps_highest_points() -> None:
    xs, ys = np.meshgrid(np.linspace(0.0, 6.0, 4), np.linspace(0.0, 6.0, 4), indexing="ij")
    top = np.column_stack((xs.ravel(), ys.ravel(), np.full(xs.size, 10.0)))
    side = np.column_stack((xs.ravel(), ys.ravel(), np.full(xs.size, 4.0)))
    points = np.vstack((top, side))

    filtered = extract_top_visible_layer(points, grid_mm=2.0, z_band_mm=1.0)

    assert filtered.shape[0] == top.shape[0]
    assert np.min(filtered[:, 2]) > 9.0


def test_filter_registration_points_removes_dominant_background_plane() -> None:
    xs, ys = np.meshgrid(np.linspace(-20.0, 20.0, 12), np.linspace(-20.0, 20.0, 12), indexing="ij")
    plane = np.column_stack((xs.ravel(), ys.ravel(), np.zeros(xs.size)))
    part = np.array(
        [
            [-2.0, -2.0, 6.0],
            [-2.0, 2.0, 6.0],
            [2.0, -2.0, 6.0],
            [2.0, 2.0, 6.0],
            [0.0, 0.0, 10.0],
        ],
        dtype=float,
    )
    points = np.vstack((plane, part))

    filtered = filter_registration_points(
        points,
        PointCloudFilterConfig(
            voxel_size_mm=0.0,
            nb_neighbors=4,
            std_ratio=3.0,
            remove_dominant_plane=True,
            plane_distance_mm=0.2,
            min_plane_points=20,
        ),
    )

    assert filtered.shape[0] == part.shape[0]
    assert np.min(filtered[:, 2]) > 1.0
