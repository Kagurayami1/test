"""Background capture: camera point cloud → PCD file."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal

from welding_app.backend.hardware.app_runtime import get_persistent_camera


class CameraCaptureSignals(QObject):
    finished = Signal(bool, str, bool)  # ok, path_or_err_msg, open_geometry_after


class CameraPointCloudCaptureRunnable(QRunnable):
    """Call :meth:`~CameraBackend.capture_point_cloud_pcd` on worker thread."""

    def __init__(self, signals: CameraCaptureSignals, output_path: Path, *, open_geometry_after: bool) -> None:
        super().__init__()
        self._signals = signals
        self._path = Path(output_path)
        self._open_geometry_after = bool(open_geometry_after)
        self.setAutoDelete(True)

    def run(self) -> None:
        try:
            camera = get_persistent_camera()
            if camera is None or not camera.is_connected():
                self._signals.finished.emit(False, "相机未连接，请先在「设备管理」中连接全局相机。", self._open_geometry_after)
                return
            resolved = camera.capture_point_cloud_pcd(self._path)
            self._signals.finished.emit(True, str(resolved), self._open_geometry_after)
        except Exception as exc:  # noqa: BLE001
            self._signals.finished.emit(False, str(exc), self._open_geometry_after)
