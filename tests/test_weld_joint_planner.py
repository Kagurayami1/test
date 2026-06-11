from __future__ import annotations

import numpy as np

from welding_app.backend.simulation.weld_joint_planner import (
    choose_joint_solution_by_continuity,
    connect_joint_waypoints,
    plan_joint_connection,
)


class _FakePlanner:
    def __init__(
        self,
        *,
        collision_fn,
        joint_limits,
        step_size,
        max_iterations,
        goal_tolerance,
        interp_resolution,
    ) -> None:
        self.collision_fn = collision_fn
        self.joint_limits = joint_limits
        self.step_size = step_size
        self.max_iterations = max_iterations
        self.goal_tolerance = goal_tolerance
        self.interp_resolution = interp_resolution

    def plan(self, start: np.ndarray, goal: np.ndarray, **kwargs):
        bypass = np.array([0.5, 0.8], dtype=np.float64)
        return type(
            "Result",
            (),
            {
                "success": True,
                "path": [start.copy(), bypass, goal.copy()],
                "message": "fake rrt success",
            },
        )()


def test_plan_joint_connection_uses_direct_path_when_clear() -> None:
    start = np.array([0.0, 0.0], dtype=np.float64)
    goal = np.array([1.0, 0.0], dtype=np.float64)

    result = plan_joint_connection(
        start,
        goal,
        collision_fn=lambda _q: False,
        joint_limits=np.array([[-2.0, 2.0], [-2.0, 2.0]], dtype=np.float64),
        planner_cls=_FakePlanner,
    )

    assert result.success
    assert result.method == "direct"
    assert len(result.path) == 2
    np.testing.assert_allclose(result.path[0], start)
    np.testing.assert_allclose(result.path[-1], goal)


def test_plan_joint_connection_uses_rrt_when_direct_path_collides() -> None:
    start = np.array([0.0, 0.0], dtype=np.float64)
    goal = np.array([1.0, 0.0], dtype=np.float64)

    def collision_fn(q: np.ndarray) -> bool:
        return abs(float(q[0]) - 0.5) < 0.08 and abs(float(q[1])) < 0.2

    result = plan_joint_connection(
        start,
        goal,
        collision_fn=collision_fn,
        joint_limits=np.array([[-2.0, 2.0], [-2.0, 2.0]], dtype=np.float64),
        planner_cls=_FakePlanner,
    )

    assert result.success
    assert result.method == "rrt"
    assert len(result.path) == 3
    assert not any(collision_fn(q) for q in result.path)
    np.testing.assert_allclose(result.path[0], start)
    np.testing.assert_allclose(result.path[-1], goal)


def test_plan_joint_connection_default_sampling_catches_narrow_mid_segment_collision() -> None:
    start = np.array([0.0, 0.0], dtype=np.float64)
    goal = np.array([1.0, 0.0], dtype=np.float64)

    def collision_fn(q: np.ndarray) -> bool:
        return abs(float(q[0]) - (16.0 / 31.0)) < 0.006 and abs(float(q[1])) < 0.2

    result = plan_joint_connection(
        start,
        goal,
        collision_fn=collision_fn,
        joint_limits=np.array([[-2.0, 2.0], [-2.0, 2.0]], dtype=np.float64),
        planner_cls=_FakePlanner,
    )

    assert result.success
    assert result.method == "rrt"


def test_choose_joint_solution_by_continuity_prefers_small_joint_change() -> None:
    reference = np.array([0.0, 0.1, -0.2], dtype=np.float64)
    far = np.array([1.6, 0.1, -0.2], dtype=np.float64)
    near = np.array([0.05, 0.08, -0.18], dtype=np.float64)

    chosen = choose_joint_solution_by_continuity(reference, [far, near])

    np.testing.assert_allclose(chosen, near)


def test_choose_joint_solution_by_continuity_unwraps_equivalent_angle_near_reference() -> None:
    reference = np.deg2rad(np.array([-90.0], dtype=np.float64))
    equivalent_far = np.deg2rad(np.array([270.0], dtype=np.float64))
    fallback = np.deg2rad(np.array([-80.0], dtype=np.float64))

    chosen = choose_joint_solution_by_continuity(
        reference,
        [fallback, equivalent_far],
        joint_limits=np.deg2rad(np.array([[-360.0, 360.0]], dtype=np.float64)),
    )

    np.testing.assert_allclose(chosen, reference, atol=1e-12)


def test_connect_joint_waypoints_runs_planner_for_each_goal() -> None:
    start = np.array([0.0, 0.0], dtype=np.float64)
    goals = [
        np.array([1.0, 0.0], dtype=np.float64),
    ]

    def collision_fn(q: np.ndarray) -> bool:
        return abs(float(q[0]) - 0.5) < 0.08 and abs(float(q[1])) < 0.2

    result = connect_joint_waypoints(
        start,
        goals,
        segment_name="weld_end_retreat_to_photo",
        collision_fn=collision_fn,
        joint_limits=np.array([[-2.0, 2.0], [-2.0, 2.0]], dtype=np.float64),
        planner_cls=_FakePlanner,
    )

    assert result.success
    assert result.summaries == ["weld_end_retreat_to_photo:rrt/3点"]
    assert len(result.path) == 3
