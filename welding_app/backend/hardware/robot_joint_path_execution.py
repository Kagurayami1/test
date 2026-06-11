from __future__ import annotations

import threading
import time
from typing import Callable, Protocol, Sequence

import numpy as np


class JointPathRobot(Protocol):
    def move_joint_positions(self, radians: Sequence[float]) -> None: ...

    def get_joint_positions_radians(self) -> Sequence[float] | None: ...

    def joint_command_limits_radians(self) -> Sequence[tuple[float, float]] | None: ...

    def emergency_stop(self) -> None: ...


class JointPathExecutionTimeout(TimeoutError):
    def __init__(self, message: str, *, executed_waypoints: int) -> None:
        super().__init__(message)
        self.executed_waypoints = int(executed_waypoints)


class JointPathSafetyError(RuntimeError):
    def __init__(self, message: str, *, executed_waypoints: int = 0) -> None:
        super().__init__(message)
        self.executed_waypoints = int(executed_waypoints)


def execute_joint_path(
    robot: JointPathRobot,
    path: Sequence[Sequence[float]] | np.ndarray,
    *,
    cancel_event: threading.Event,
    poll_interval_s: float = 0.08,
    point_timeout_s: float = 20.0,
    settle_tolerance_rad: float = 0.015,
    no_motion_timeout_s: float = 3.0,
    motion_epsilon_rad: float = 0.001,
    progress_callback: Callable[[str], None] | None = None,
) -> int:
    points = np.asarray(path, dtype=np.float64)
    if points.ndim != 2 or points.shape[0] < 2 or points.shape[1] < 1:
        raise ValueError("joint path must be a 2D array with at least two points")

    current_joints = robot.get_joint_positions_radians()
    limits = _joint_command_limits(robot, points.shape[1])
    if current_joints is not None:
        points = unwrap_joint_path_for_command_limits(points, current_joints, limits)
    _validate_path_limits(points, limits)

    executed = 0
    for target in points[1:]:
        if cancel_event.is_set():
            _abort_quietly(robot)
            return executed
        robot.move_joint_positions(tuple(float(x) for x in target))
        executed += 1
        _emit_motion_trace(robot, progress_callback)
        try:
            _wait_until_reached(
                robot,
                target,
                cancel_event=cancel_event,
                poll_interval_s=poll_interval_s,
                point_timeout_s=point_timeout_s,
                settle_tolerance_rad=settle_tolerance_rad,
                no_motion_timeout_s=no_motion_timeout_s,
                motion_epsilon_rad=motion_epsilon_rad,
            )
        except TimeoutError as exc:
            _abort_quietly(robot)
            raise JointPathExecutionTimeout(str(exc), executed_waypoints=executed) from exc
    return executed


def unwrap_joint_path_for_command_limits(
    path: Sequence[Sequence[float]] | np.ndarray,
    reference: Sequence[float],
    joint_limits: Sequence[tuple[float, float]] | np.ndarray | None,
) -> np.ndarray:
    points = np.asarray(path, dtype=np.float64)
    if points.ndim != 2:
        raise ValueError("joint path must be a 2D array")
    result = points.copy()
    ref = np.asarray(reference, dtype=np.float64).ravel()
    n = min(result.shape[1], ref.size)
    if n == 0:
        return result
    limits = _normalize_limits(joint_limits, n)
    prev = ref[:n].copy()
    for row_idx in range(result.shape[0]):
        raw = result[row_idx, :n]
        chosen = np.empty_like(raw)
        for col_idx, value in enumerate(raw):
            chosen[col_idx] = _choose_equivalent_angle(
                float(value),
                float(prev[col_idx]),
                limits[col_idx] if limits is not None else None,
                joint_index=col_idx,
            )
        result[row_idx, :n] = chosen
        prev = result[row_idx, :n].copy()
    return result


def _choose_equivalent_angle(
    value: float,
    reference: float,
    limit: tuple[float, float] | None,
    *,
    joint_index: int,
) -> float:
    candidates = [value + (2.0 * np.pi) * k for k in range(-2, 3)]
    if limit is not None:
        lo, hi = limit
        candidates = [x for x in candidates if lo <= x <= hi]
        if not candidates:
            raise JointPathSafetyError(
                "真实机器人路径下发已阻断："
                f"J{joint_index + 1} 目标角 {np.degrees(value):.3f}° "
                "没有落在控制器限位内的 +/-360° 等效角。"
            )
    return min(candidates, key=lambda x: abs(x - reference))


def _validate_path_limits(points: np.ndarray, limits: np.ndarray | None) -> None:
    if limits is None:
        return
    n = min(points.shape[1], limits.shape[0])
    for row_idx, row in enumerate(points):
        for col_idx in range(n):
            lo, hi = limits[col_idx]
            value = float(row[col_idx])
            if not lo <= value <= hi:
                raise JointPathSafetyError(
                    "真实机器人路径下发已阻断："
                    f"第 {row_idx} 个路径点 J{col_idx + 1}={np.degrees(value):.3f}° "
                    f"超出控制器限位 [{np.degrees(lo):.1f}, {np.degrees(hi):.1f}]°。",
                )


def _joint_command_limits(robot: JointPathRobot, joint_count: int) -> np.ndarray | None:
    getter = getattr(robot, "joint_command_limits_radians", None)
    if not callable(getter):
        return None
    return _normalize_limits(getter(), joint_count)


def _normalize_limits(
    joint_limits: Sequence[tuple[float, float]] | np.ndarray | None,
    joint_count: int,
) -> np.ndarray | None:
    if joint_limits is None:
        return None
    arr = np.asarray(joint_limits, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 2 or arr.shape[0] < joint_count:
        return None
    return arr[:joint_count].copy()


def _emit_motion_trace(robot: JointPathRobot, progress_callback: Callable[[str], None] | None) -> None:
    if progress_callback is None:
        return
    trace = str(getattr(robot, "last_motion_command_trace", "") or "").strip()
    if trace:
        progress_callback(trace)


def _wait_until_reached(
    robot: JointPathRobot,
    target: np.ndarray,
    *,
    cancel_event: threading.Event,
    poll_interval_s: float,
    point_timeout_s: float,
    settle_tolerance_rad: float,
    no_motion_timeout_s: float,
    motion_epsilon_rad: float,
) -> None:
    deadline = time.monotonic() + max(0.01, float(point_timeout_s))
    interval = max(0.0, float(poll_interval_s))
    last_current: np.ndarray | None = None
    last_motion_time = time.monotonic()
    while True:
        if cancel_event.is_set():
            _abort_quietly(robot)
            return
        joints = robot.get_joint_positions_radians()
        if joints is None:
            return
        current = np.asarray(joints, dtype=np.float64).ravel()
        n = min(current.size, target.size)
        if n > 0 and float(np.max(np.abs(current[:n] - target[:n]))) <= settle_tolerance_rad:
            return
        if n > 0:
            current_n = current[:n]
            if last_current is None:
                last_current = current_n.copy()
                last_motion_time = time.monotonic()
            elif float(np.max(np.abs(current_n - last_current))) > motion_epsilon_rad:
                last_current = current_n.copy()
                last_motion_time = time.monotonic()
            elif time.monotonic() - last_motion_time >= max(0.01, float(no_motion_timeout_s)):
                raise TimeoutError("robot accepted waypoint but joint feedback did not change")
        if time.monotonic() >= deadline:
            raise TimeoutError("robot did not reach joint waypoint before timeout")
        if interval > 0.0:
            time.sleep(interval)


def _abort_quietly(robot: JointPathRobot) -> None:
    try:
        robot.emergency_stop()
    except Exception:
        pass
