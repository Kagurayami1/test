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


@dataclass(frozen=True)
class ConnectedWaypointsResult:
    success: bool
    path: list[np.ndarray]
    summaries: list[str]
    message: str = ""


def _unwrap_angle_near_reference(
    angle: float,
    reference: float,
    *,
    limits: tuple[float, float] | None = None,
) -> float:
    best = float(angle)
    best_cost = abs(best - float(reference))
    for k in range(-2, 3):
        candidate = float(angle) + float(k) * 2.0 * np.pi
        if limits is not None:
            lo, hi = limits
            if candidate < lo - 1e-9 or candidate > hi + 1e-9:
                continue
        cost = abs(candidate - float(reference))
        if cost < best_cost:
            best = candidate
            best_cost = cost
    return best


def unwrap_joint_solution_near_reference(
    reference: np.ndarray,
    solution: np.ndarray,
    *,
    joint_limits: np.ndarray | None = None,
) -> np.ndarray:
    """Return an equivalent revolute-joint solution closest to a reference state."""
    ref = np.asarray(reference, dtype=np.float64).reshape(-1)
    sol = np.asarray(solution, dtype=np.float64).reshape(-1).copy()
    count = min(len(ref), len(sol))
    limits = None
    if joint_limits is not None:
        limits = np.asarray(joint_limits, dtype=np.float64)
    for index in range(count):
        limit_pair = None
        if limits is not None and limits.ndim == 2 and index < limits.shape[0]:
            limit_pair = (float(limits[index, 0]), float(limits[index, 1]))
        sol[index] = _unwrap_angle_near_reference(
            float(sol[index]),
            float(ref[index]),
            limits=limit_pair,
        )
    return sol


def joint_solution_continuity_cost(
    reference: np.ndarray,
    solution: np.ndarray,
    *,
    joint_limits: np.ndarray | None = None,
) -> float:
    ref = np.asarray(reference, dtype=np.float64).reshape(-1)
    sol = unwrap_joint_solution_near_reference(
        ref,
        np.asarray(solution, dtype=np.float64).reshape(-1),
        joint_limits=joint_limits,
    )
    count = min(len(ref), len(sol))
    if count <= 0:
        return float("inf")
    delta = sol[:count] - ref[:count]
    wrist_weight = np.ones(count, dtype=np.float64)
    if count >= 6:
        wrist_weight[3:6] = 1.35
    return float(np.linalg.norm(delta * wrist_weight))


def choose_joint_solution_by_continuity(
    reference: np.ndarray,
    solutions: list[np.ndarray],
    *,
    joint_limits: np.ndarray | None = None,
) -> np.ndarray | None:
    """Choose the feasible IK solution that changes joints the least."""
    if not solutions:
        return None
    ref = np.asarray(reference, dtype=np.float64).reshape(-1)
    best_solution: np.ndarray | None = None
    best_cost = float("inf")
    for solution in solutions:
        unwrapped = unwrap_joint_solution_near_reference(
            ref,
            np.asarray(solution, dtype=np.float64).reshape(-1),
            joint_limits=joint_limits,
        )
        cost = joint_solution_continuity_cost(ref, unwrapped, joint_limits=joint_limits)
        if cost < best_cost:
            best_solution = unwrapped.copy()
            best_cost = cost
    return best_solution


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
    direct_samples: int = 32,
    step_size: float = 0.08,
    max_iterations: int = 4500,
    goal_tolerance: float = 0.035,
    interp_resolution: float = 0.015,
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


def connect_joint_waypoints(
    start: np.ndarray,
    goals: list[np.ndarray],
    *,
    segment_name: str,
    collision_fn: Callable[[np.ndarray], bool],
    joint_limits: np.ndarray,
    planner_cls=RRTConnect,
    direct_samples: int = 32,
    step_size: float = 0.08,
    max_iterations: int = 4500,
    goal_tolerance: float = 0.035,
    interp_resolution: float = 0.015,
    allow_start_collision: bool = False,
) -> ConnectedWaypointsResult:
    """Connect a sequence of joint goals without bypassing collision planning."""
    path = [np.asarray(start, dtype=np.float64).copy()]
    summaries: list[str] = []
    for goal in goals:
        connection = plan_joint_connection(
            path[-1],
            np.asarray(goal, dtype=np.float64),
            collision_fn=collision_fn,
            joint_limits=joint_limits,
            planner_cls=planner_cls,
            direct_samples=direct_samples,
            step_size=step_size,
            max_iterations=max_iterations,
            goal_tolerance=goal_tolerance,
            interp_resolution=interp_resolution,
            allow_start_collision=allow_start_collision,
        )
        if not connection.success:
            return ConnectedWaypointsResult(
                False,
                [],
                summaries,
                connection.message,
            )
        path.extend(connection.path[1:])
        summaries.append(f"{segment_name}:{connection.method}/{len(connection.path)}点")
    return ConnectedWaypointsResult(True, path, summaries)
