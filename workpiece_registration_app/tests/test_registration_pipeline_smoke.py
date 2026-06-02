from __future__ import annotations

import numpy as np

from registration_app.services.registration_pipeline import run_fine_registration


def test_run_fine_registration_recovers_simple_translation() -> None:
    xs, ys, zs = np.meshgrid(
        np.linspace(0.0, 20.0, 5),
        np.linspace(0.0, 15.0, 4),
        np.linspace(0.0, 10.0, 3),
        indexing="ij",
    )
    model_points = np.column_stack((xs.ravel(), ys.ravel(), zs.ravel()))
    expected = np.eye(4)
    expected[:3, 3] = [4.0, -3.0, 2.0]
    observed_points = model_points + expected[:3, 3]

    result = run_fine_registration(
        source_points=model_points,
        target_points=observed_points,
        initial_transform=np.eye(4),
        max_correspondence_distance_mm=8.0,
    )

    np.testing.assert_allclose(result.transform[:3, 3], expected[:3, 3], atol=0.2)
    assert result.fitness > 0.95
    assert result.rmse_mm < 0.2


def test_run_fine_registration_filters_non_finite_target_points() -> None:
    model_points = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=float,
    )
    target_points = model_points + np.array([2.0, 3.0, 4.0])
    target_points = np.vstack((target_points, [[np.nan, 0.0, 0.0], [0.0, np.inf, 0.0]]))

    result = run_fine_registration(
        source_points=model_points,
        target_points=target_points,
        initial_transform=np.eye(4),
        max_correspondence_distance_mm=10.0,
    )

    np.testing.assert_allclose(result.transform[:3, 3], [2.0, 3.0, 4.0], atol=0.2)


def test_run_fine_registration_filters_far_outliers_before_icp() -> None:
    xs, ys, zs = np.meshgrid(
        np.linspace(0.0, 10.0, 4),
        np.linspace(0.0, 10.0, 4),
        np.linspace(0.0, 10.0, 4),
        indexing="ij",
    )
    model_points = np.column_stack((xs.ravel(), ys.ravel(), zs.ravel()))
    target_points = model_points + np.array([3.0, -2.0, 1.0])
    target_points = np.vstack((target_points, [[1000.0, 1000.0, 1000.0]]))

    result = run_fine_registration(
        source_points=model_points,
        target_points=target_points,
        initial_transform=np.eye(4),
        max_correspondence_distance_mm=8.0,
    )

    np.testing.assert_allclose(result.transform[:3, 3], [3.0, -2.0, 1.0], atol=0.3)
