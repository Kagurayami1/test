from __future__ import annotations

import threading
from typing import Sequence

import numpy as np
from PySide6.QtCore import QObject, QRunnable, Signal

from welding_app.backend.hardware.app_runtime import get_persistent_robot
from welding_app.backend.hardware.probe_control import suppress_periodic_hardware_probe
from welding_app.backend.hardware.robot_joint_path_execution import (
    JointPathExecutionTimeout,
    JointPathSafetyError,
    execute_joint_path,
)


class RobotJointPathExecutionSignals(QObject):
    progress = Signal(str, str)  # message, level
    finished = Signal(bool, str, int)  # ok, message, executed_waypoints


class RobotJointPathExecutionRunnable(QRunnable):
    """Run a simulation joint path on the persistent real robot."""

    def __init__(
        self,
        signals: RobotJointPathExecutionSignals,
        path: Sequence[Sequence[float]] | np.ndarray,
        *,
        cancel_event: threading.Event,
    ) -> None:
        super().__init__()
        self._signals = signals
        self._path = np.asarray(path, dtype=np.float64)
        self._cancel_event = cancel_event
        self.setAutoDelete(True)

    def run(self) -> None:
        try:
            robot = get_persistent_robot()
            if robot is None or not robot.is_connected():
                self._signals.finished.emit(False, "机器人未连接，无法执行真实运动。", 0)
                return
            with suppress_periodic_hardware_probe():
                executed = execute_joint_path(
                    robot,
                    self._path,
                    cancel_event=self._cancel_event,
                    point_timeout_s=60.0,
                    progress_callback=lambda text: self._signals.progress.emit(text, "INFO"),
                )
            if self._cancel_event.is_set():
                self._signals.finished.emit(False, "真实机器人运动已被停止。", executed)
                return
            self._signals.finished.emit(True, "真实机器人路径执行完成。", executed)
        except JointPathExecutionTimeout as exc:
            self._signals.finished.emit(False, str(exc), exc.executed_waypoints)
        except JointPathSafetyError as exc:
            self._signals.finished.emit(False, str(exc), exc.executed_waypoints)
        except Exception as exc:  # noqa: BLE001
            self._signals.finished.emit(False, str(exc), 0)
