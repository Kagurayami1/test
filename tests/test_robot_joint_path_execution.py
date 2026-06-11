from __future__ import annotations

import threading

import numpy as np

from welding_app.backend.hardware.robot_joint_path_execution import (
    JointPathSafetyError,
    execute_joint_path,
    unwrap_joint_path_for_command_limits,
)


class FakeRobot:
    def __init__(self) -> None:
        self.targets: list[tuple[float, ...]] = []
        self.stopped = False
        self.last_motion_command_trace = ""
        self._current: tuple[float, ...] | None = None

    def move_joint_positions(self, radians):
        target = tuple(float(x) for x in radians)
        self.targets.append(target)
        self._current = target

    def get_joint_positions_radians(self):
        return self._current

    def joint_command_limits_radians(self):
        return tuple((np.deg2rad(lo), np.deg2rad(hi)) for lo, hi in JAKA_LIMITS_DEG)

    def emergency_stop(self):
        self.stopped = True


JAKA_LIMITS_DEG = (
    (-360.0, 360.0),
    (-85.0, 265.0),
    (-175.0, 175.0),
    (-85.0, 265.0),
    (-360.0, 360.0),
    (-190.0, 10.0),
)


def test_unwrap_joint_path_uses_controller_limits_from_teach_pendant() -> None:
    path = np.radians(
        np.asarray(
            [
                [-90.0, 80.0, -70.0, 70.0, -268.0, -91.0],
                [-80.0, 40.0, -50.0, 40.0, 61.0, -170.0],
            ],
            dtype=np.float64,
        )
    )
    current = path[0]

    unwrapped = unwrap_joint_path_for_command_limits(
        path,
        current,
        tuple((np.deg2rad(lo), np.deg2rad(hi)) for lo, hi in JAKA_LIMITS_DEG),
    )

    target_deg = np.degrees(unwrapped[1])
    assert abs(target_deg[4] - (61.0 - 360.0)) < 1e-6
    assert abs(target_deg[5] - -170.0) < 1e-6


def test_execute_joint_path_blocks_target_outside_controller_limits_before_sending() -> None:
    robot = FakeRobot()
    robot._current = tuple(np.radians([-90.0, 80.0, -70.0, 70.0, -268.0, -91.0]))
    path = np.radians(
        np.asarray(
            [
                [-90.0, 80.0, -70.0, 70.0, -268.0, -91.0],
                [-80.0, 40.0, -50.0, 40.0, 61.0, 14.0],
            ],
            dtype=np.float64,
        )
    )

    try:
        execute_joint_path(robot, path, cancel_event=threading.Event())
    except JointPathSafetyError as exc:
        assert "J6" in str(exc)
        assert exc.executed_waypoints == 0
    else:
        raise AssertionError("expected JointPathSafetyError")

    assert robot.targets == []


def test_execute_joint_path_moves_waypoints_after_anchor() -> None:
    robot = FakeRobot()
    robot._current = (0.0, 0.0)
    path = np.asarray([[0.0, 0.0], [0.1, -0.1], [0.2, -0.2]], dtype=np.float64)

    executed = execute_joint_path(
        robot,
        path,
        cancel_event=threading.Event(),
        poll_interval_s=0.0,
        point_timeout_s=0.1,
    )

    assert executed == 2
    assert robot.targets == [(0.1, -0.1), (0.2, -0.2)]
