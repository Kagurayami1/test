from __future__ import annotations

import numpy as np

from registration_app.services.registration_pipeline import (
    evaluate_registration_global,
    run_centroid_coarse_registration,
    run_fine_registration,
    run_local_roi_registration,
)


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
    assert result.global_fitness > 0.95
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


def test_run_fine_registration_preserves_good_initial_pose_for_partial_target() -> None:
    xs, ys, zs = np.meshgrid(
        np.linspace(0.0, 30.0, 7),
        np.linspace(0.0, 20.0, 5),
        np.linspace(0.0, 8.0, 3),
        indexing="ij",
    )
    model_points = np.column_stack((xs.ravel(), ys.ravel(), zs.ravel()))
    expected = np.eye(4)
    expected[:3, 3] = [45.0, -30.0, 12.0]
    observed_partial = model_points[model_points[:, 0] >= 15.0] + expected[:3, 3]

    result = run_fine_registration(
        source_points=model_points,
        target_points=observed_partial,
        initial_transform=expected,
        max_correspondence_distance_mm=8.0,
    )

    np.testing.assert_allclose(result.transform[:3, 3], expected[:3, 3], atol=3.0)
    assert result.global_fitness > 0.35


def test_run_coarse_registration_ignores_background_plane_centroid() -> None:
    xs, ys, zs = np.meshgrid(
        np.linspace(0.0, 8.0, 4),
        np.linspace(0.0, 8.0, 4),
        np.linspace(2.0, 8.0, 3),
        indexing="ij",
    )
    source_points = np.column_stack((xs.ravel(), ys.ravel(), zs.ravel()))
    expected_translation = np.array([20.0, -15.0, 5.0])
    target_part = source_points + expected_translation
    px, py = np.meshgrid(np.linspace(-80.0, 80.0, 16), np.linspace(-80.0, 80.0, 16), indexing="ij")
    background = np.column_stack((px.ravel(), py.ravel(), np.zeros(px.size)))
    target_points = np.vstack((target_part, background))

    result = run_centroid_coarse_registration(source_points, target_points)

    np.testing.assert_allclose(result.transform[:3, 3], expected_translation, atol=8.0)
    assert result.global_fitness > 0.5


def test_evaluate_registration_global_detects_large_misalignment() -> None:
    source = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [0.0, 10.0, 0.0]], dtype=float)
    target = source + np.array([0.0, 0.0, 0.0])
    good = np.eye(4)
    bad = np.eye(4)
    bad[2, 3] = 500.0

    good_fit, _ = evaluate_registration_global(source, target, good, max_correspondence_distance_mm=5.0)
    bad_fit, _ = evaluate_registration_global(source, target, bad, max_correspondence_distance_mm=5.0)
    assert good_fit > 0.9
    assert bad_fit < 0.1


def test_local_roi_registration_refines_small_residual_with_background() -> None:
    xs, ys, zs = np.meshgrid(
        np.linspace(0.0, 40.0, 9),
        np.linspace(0.0, 25.0, 6),
        np.linspace(0.0, 6.0, 3),
        indexing="ij",
    )
    source = np.column_stack((xs.ravel(), ys.ravel(), zs.ravel()))
    expected = np.eye(4)
    expected[:3, 3] = [30.0, -12.0, 4.0]
    target_part = source + expected[:3, 3]
    bx, by = np.meshgrid(np.linspace(-200.0, 200.0, 20), np.linspace(-200.0, 200.0, 20), indexing="ij")
    background = np.column_stack((bx.ravel(), by.ravel(), np.full(bx.size, -40.0)))
    target = np.vstack((target_part, background))
    initial = expected.copy()
    initial[:3, 3] += [2.2, -1.6, 0.8]

    result = run_local_roi_registration(
        source,
        target,
        initial,
        roi_distance_mm=8.0,
        max_correspondence_distance_mm=3.0,
        use_point_to_plane=False,
        icp_max_iteration=120,
        already_prepared=True,
    )

    np.testing.assert_allclose(result.transform[:3, 3], expected[:3, 3], atol=0.6)
    assert result.global_fitness > 0.9
