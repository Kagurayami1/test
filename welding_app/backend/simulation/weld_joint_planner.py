from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

import numpy as np

from .path_planner import RRTConnect


class _JointPlanner(Protocol):
    def plan(self, start: np.ndarray, goal: np.ndarray):
        ...


@dataclass(frozen=True)
class JointConnectionResult:
    success: bool
    path: list[np.ndarray]
    method: str
    message: str = ""


def _segment_has_collision(
    start: np.ndarray,
    goal: np.ndarray,
    collision_fn: Callable[[np.ndarray], bool],
    *,
    samples: int,
) -> bool:
    count = max(int(samples), 2)
    for t in np.linspace(0.0, 1.0, count, endpoint=True):
        q = (1.0 - t) * start + t * goal
        if collision_fn(q):
            return True
    return False


def plan_joint_connection(
    start: np.ndarray,
    goal: np.ndarray,
    *,
    collision_fn: Callable[[np.ndarray], bool],
    joint_limits: np.ndarray,
    planner_cls=RRTConnect,
    direct_samples: int = 16,
    step_size: float = 0.12,
    max_iterations: int = 4500,
    goal_tolerance: float = 0.035,
    interp_resolution: float = 0.025,
    allow_start_collision: bool = False,
) -> JointConnectionResult:
    """Connect two joint states, using RRT-Connect only when direct motion collides."""
    start_q = np.asarray(start, dtype=np.float64).copy()
    goal_q = np.asarray(goal, dtype=np.float64).copy()
    if not _segment_has_collision(
        start_q,
        goal_q,
        collision_fn,
        samples=direct_samples,
    ):
        return JointConnectionResult(True, [start_q, goal_q], "direct")

    planner: _JointPlanner = planner_cls(
        collision_fn=collision_fn,
        joint_limits=np.asarray(joint_limits, dtype=np.float64),
        step_size=step_size,
        max_iterations=max_iterations,
        goal_tolerance=goal_tolerance,
        interp_resolution=interp_resolution,
    )
    result = planner.plan(start_q, goal_q, allow_start_collision=allow_start_collision)
    if result.success and result.path:
        return JointConnectionResult(
            True,
            [np.asarray(q, dtype=np.float64).copy() for q in result.path],
            "rrt",
            getattr(result, "message", ""),
        )
    return JointConnectionResult(
        False,
        [],
        "failed",
        getattr(result, "message", "RRT-Connect 未找到无碰撞路径"),
    )
