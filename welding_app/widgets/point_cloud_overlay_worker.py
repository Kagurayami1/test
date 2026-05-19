"""Background transform: camera PCD → MuJoCo simulation overlay (keeps UI responsive)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal

from welding_app.backend.vision.point_cloud_overlay import (
    PointCloudOverlayResult,
    transform_capture_to_mujoco_sim,
)


class PointCloudOverlaySignals(QObject):
    finished = Signal(bool, object, str)  # ok, PointCloudOverlayResult|None, err_or_empty


class PointCloudOverlayRunnable(QRunnable):
    def __init__(
        self,
        signals: PointCloudOverlaySignals,
        *,
        pcd_path: Path,
        robot_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float],
        handeye_path: Path,
        overlay_config_path: Path,
        max_points: int,
        read_max_points: int,
    ) -> None:
        super().__init__()
        self._signals = signals
        self._pcd_path = Path(pcd_path)
        self._tcp = robot_tcp_xyzrpy_mm_deg
        self._handeye_path = Path(handeye_path)
        self._overlay_config_path = Path(overlay_config_path)
        self._max_points = int(max_points)
        self._read_max_points = int(read_max_points)
        self.setAutoDelete(True)

    def run(self) -> None:
        try:
            result = transform_capture_to_mujoco_sim(
                self._pcd_path,
                robot_tcp_xyzrpy_mm_deg=self._tcp,
                handeye_path=self._handeye_path,
                overlay_config_path=self._overlay_config_path,
                max_points=self._max_points,
                read_max_points=self._read_max_points,
            )
            self._signals.finished.emit(True, result, "")
        except Exception as exc:  # noqa: BLE001
            self._signals.finished.emit(False, None, str(exc))
