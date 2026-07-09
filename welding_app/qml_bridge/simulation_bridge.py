from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from welding_app.config import DEFAULT_SIM_MODEL_KEY
from welding_app.qml_bridge.log_model import LogModel


class SimulationBridge(QObject):
    """Connect QML task controls to the existing QWidget MuJoCo simulation view."""

    stateChanged = Signal()
    cameraOrientationChanged = Signal()

    def __init__(self, log_model: LogModel | None = None) -> None:
        super().__init__()
        self._log_model = log_model
        self._view: Any | None = None
        self._viewport_attached = False
        self._current_model_key = DEFAULT_SIM_MODEL_KEY
        self._status_text = "simulation viewport pending"
        self._paused = True
        self._joint_values = [0.0] * 6
        self._joint_mirror_enabled = False
        self._tcp_mirror_enabled = False
        self._camera_azimuth = 135.0
        self._camera_elevation = -22.0

    @Property(bool, notify=stateChanged)
    def viewportAttached(self) -> bool:
        return self._viewport_attached

    @Property(str, notify=stateChanged)
    def currentModelKey(self) -> str:
        return self._current_model_key

    @Property(str, notify=stateChanged)
    def statusText(self) -> str:
        return self._status_text

    @Property(bool, notify=stateChanged)
    def paused(self) -> bool:
        return self._paused

    @Property(bool, notify=stateChanged)
    def jointMirrorEnabled(self) -> bool:
        return self._joint_mirror_enabled

    @Property(bool, notify=stateChanged)
    def tcpMirrorEnabled(self) -> bool:
        return self._tcp_mirror_enabled

    @Property(float, notify=cameraOrientationChanged)
    def cameraAzimuth(self) -> float:
        return self._camera_azimuth

    @Property(float, notify=cameraOrientationChanged)
    def cameraElevation(self) -> float:
        return self._camera_elevation

    def attach_view(self, view: Any) -> None:
        self._view = view
        self._viewport_attached = True
        self._status_text = "simulation ready"
        if hasattr(view, "logMessage"):
            view.logMessage.connect(lambda message, level: self._append_log(level, message))
        if hasattr(view, "modelLoaded"):
            view.modelLoaded.connect(self._on_model_loaded)
        if hasattr(view, "realRobotMirrorDisabledForSimTest"):
            view.realRobotMirrorDisabledForSimTest.connect(
                lambda: self.setJointMirrorEnabled(False)
            )
        if hasattr(view, "realRobotTcpMirrorDisabledForSimTest"):
            view.realRobotTcpMirrorDisabledForSimTest.connect(
                lambda: self.setTcpMirrorEnabled(False)
            )
        if hasattr(view, "simulationPauseStateChanged"):
            view.simulationPauseStateChanged.connect(self._on_pause_state_changed)
        if hasattr(view, "cameraOrientationChanged"):
            view.cameraOrientationChanged.connect(self._on_camera_orientation_changed)
        self.stateChanged.emit()

    @Slot(str, object)
    def handleTaskAction(self, action: str, payload: object = None) -> None:
        payload_dict = payload if isinstance(payload, dict) else {}
        if action == "loadSimulationModel":
            self.loadModel(str(payload_dict.get("modelKey") or self._current_model_key))
        elif action == "resetSimulation":
            self.resetSimulation()
        elif action == "pauseTask":
            self.setPaused(True)
        elif action in {"resumeTask", "simulate"}:
            self.setPaused(False)
            if action == "simulate":
                self.runPreview()
        elif action == "stopTask":
            self.setPaused(True)
        elif action == "simulateJointMove":
            self.applyJointTest()
        elif action in {"stepBackward", "stepForward"}:
            self._append_log("INFO", f"{action} requested; step playback is not wired yet")

    @Slot(str, result=bool)
    def loadModel(self, model_key: str) -> bool:
        self._current_model_key = model_key or self._current_model_key
        if self._view is None:
            self._status_text = "simulation view is not attached"
            self._append_log("WARN", self._status_text)
            self.stateChanged.emit()
            return False
        ok = bool(self._view.load_model(self._current_model_key))
        self._status_text = "simulation ready" if ok else "model load failed"
        self.stateChanged.emit()
        return ok

    @Slot()
    def resetSimulation(self) -> None:
        if self._view is None:
            self._append_log("WARN", "simulation view is not attached")
            return
        self._view.reset_simulation()
        self._paused = True
        self._status_text = "simulation reset"
        self.stateChanged.emit()

    @Slot(bool)
    def setPaused(self, paused: bool) -> None:
        self._paused = bool(paused)
        if self._view is not None:
            self._view.set_paused(self._paused)
        self._status_text = "simulation paused" if self._paused else "simulation running"
        self.stateChanged.emit()

    @Slot()
    def runPreview(self) -> None:
        if self._view is None:
            self._append_log("WARN", "simulation view is not attached")
            return
        self._view.run_weld_preview()

    @Slot(int, float)
    def setJointValue(self, index: int, value: float) -> None:
        if 0 <= index < len(self._joint_values):
            self._joint_values[index] = float(value)
            self.stateChanged.emit()

    @Slot(int, result=float)
    def jointValue(self, index: int) -> float:
        if 0 <= index < len(self._joint_values):
            return float(self._joint_values[index])
        return 0.0

    @Slot()
    def applyJointTest(self) -> None:
        if self._view is None:
            self._append_log("WARN", "simulation view is not attached")
            return
        self._view.apply_simulation_joint_targets_degrees(tuple(self._joint_values))
        self._paused = True
        self._status_text = "joint test applied"
        self.stateChanged.emit()

    @Slot(bool)
    def setJointMirrorEnabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled and self._tcp_mirror_enabled:
            self._tcp_mirror_enabled = False
            if self._view is not None:
                self._view.set_real_robot_tcp_mirror_enabled(False)
        self._joint_mirror_enabled = enabled
        if self._view is not None:
            self._view.set_real_robot_joint_mirror_enabled(enabled)
        self.stateChanged.emit()

    @Slot(bool)
    def setTcpMirrorEnabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled and self._joint_mirror_enabled:
            self._joint_mirror_enabled = False
            if self._view is not None:
                self._view.set_real_robot_joint_mirror_enabled(False)
        self._tcp_mirror_enabled = enabled
        if self._view is not None:
            self._view.set_real_robot_tcp_mirror_enabled(enabled)
        self.stateChanged.emit()

    def _on_model_loaded(self, model_key: str) -> None:
        self._current_model_key = model_key
        self._status_text = "simulation ready"
        self.stateChanged.emit()

    def _on_pause_state_changed(self, paused: bool) -> None:
        self._paused = bool(paused)
        self.stateChanged.emit()

    def _on_camera_orientation_changed(self, azimuth: float, elevation: float) -> None:
        orientation = (float(azimuth), float(elevation))
        if orientation == (self._camera_azimuth, self._camera_elevation):
            return
        self._camera_azimuth, self._camera_elevation = orientation
        self.cameraOrientationChanged.emit()

    def _append_log(self, level: str, message: str) -> None:
        if self._log_model is not None:
            self._log_model.append(level, message)
