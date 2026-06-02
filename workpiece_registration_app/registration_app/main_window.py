from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMainWindow, QMessageBox, QWidget

from registration_app.config import (
    DEFAULT_RESULT_PATH,
    DEFAULT_STL_SAMPLE_POINTS,
    TOP_DOWN_REGISTRATION,
    TOP_DOWN_STL_MIN_NORMAL_Z,
)
from registration_app.models import RegistrationMetrics, WorkpiecePoseResult
from registration_app.services.coordinate_transform import validate_rigid_transform
from registration_app.services.point_cloud_filter import TARGET_FILTER_CONFIG, filter_registration_points
from registration_app.services.point_cloud_io import load_point_cloud_points
from registration_app.services.registration_pipeline import (
    RegistrationStepResult,
    run_centroid_coarse_registration,
    run_fine_registration,
)
from registration_app.services.result_exporter import save_pose_result
from registration_app.services.stl_sampling import sample_stl_surface_points, sample_stl_top_visible_points
from registration_app.widgets.point_cloud_view import PointCloudView
from registration_app.widgets.registration_panel import RegistrationPanel
from registration_app.widgets.result_panel import ResultPanel


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("点云工件配准")
        self.target_points: np.ndarray | None = None
        self.sampled_stl_points: np.ndarray | None = None
        self.stl_path: Path | None = None
        self.current_transform = np.eye(4, dtype=float)
        self.coarse_result: RegistrationStepResult | None = None
        self.fine_result: RegistrationStepResult | None = None

        central = QWidget(self)
        layout = QHBoxLayout(central)
        self.panel = RegistrationPanel(self)
        self.view = PointCloudView(self)
        self.results = ResultPanel(self)
        layout.addWidget(self.panel, 0)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.results, 0)
        self.setCentralWidget(central)

        self.panel.pointCloudSelected.connect(self._load_point_cloud)
        self.panel.stlSelected.connect(self._load_stl)
        self.panel.manualChanged.connect(self._apply_manual_transform)
        self.panel.coarseRequested.connect(self._run_coarse)
        self.panel.fineRequested.connect(self._run_fine)
        self.panel.exportRequested.connect(self._export_result)
        self._refresh_view()

    def _load_point_cloud(self, path: str) -> None:
        try:
            raw_points = load_point_cloud_points(Path(path), voxel_size_mm=0.0)
            self.target_points = filter_registration_points(raw_points, TARGET_FILTER_CONFIG)
            self.panel.set_status(
                f"已加载点云：{len(self.target_points)} 点，已过滤无效点/离群点"
            )
            self._refresh_view()
        except Exception as exc:
            QMessageBox.critical(self, "点云加载失败", str(exc))

    def _load_stl(self, path: str) -> None:
        try:
            self.stl_path = Path(path)
            if TOP_DOWN_REGISTRATION:
                self.sampled_stl_points = sample_stl_top_visible_points(
                    self.stl_path,
                    DEFAULT_STL_SAMPLE_POINTS,
                    min_normal_z=TOP_DOWN_STL_MIN_NORMAL_Z,
                )
                self.panel.set_status(
                    f"已采样 STL（俯视顶面优先）：{len(self.sampled_stl_points)} 点"
                )
            else:
                self.sampled_stl_points = sample_stl_surface_points(self.stl_path, DEFAULT_STL_SAMPLE_POINTS)
                self.panel.set_status(f"已采样 STL：{len(self.sampled_stl_points)} 点")
            self._refresh_view()
        except Exception as exc:
            QMessageBox.critical(self, "STL 加载失败", str(exc))

    def _apply_manual_transform(self) -> None:
        tx, ty, tz, rx, ry, rz = self.panel.manual_transform_values()
        self.current_transform = _matrix_from_xyzrpy(tx, ty, tz, rx, ry, rz)
        self.coarse_result = None
        self.fine_result = None
        self.results.set_transform(self.current_transform)
        self._refresh_view()

    def _run_coarse(self) -> None:
        if not self._has_registration_inputs():
            return
        try:
            self.coarse_result = run_centroid_coarse_registration(
                self.sampled_stl_points,
                self.target_points,
            )
            self.current_transform = self.coarse_result.transform
            self.results.set_transform(self.current_transform)
            self.results.set_metrics(self.coarse_result)
            if self.coarse_result.global_fitness < 0.35:
                self.panel.set_status(
                    f"粗配准完成，但全局 fitness={self.coarse_result.global_fitness:.2f} 偏低，"
                    "建议调整手动初值后再精配准。"
                )
            else:
                self.panel.set_status("粗配准完成")
            self._refresh_view()
        except Exception as exc:
            QMessageBox.critical(self, "粗配准失败", str(exc))

    def _run_fine(self) -> None:
        if not self._has_registration_inputs():
            return
        try:
            self.fine_result = run_fine_registration(
                self.sampled_stl_points,
                self.target_points,
                self.current_transform,
                max_correspondence_distance_mm=5.0,
                use_point_to_plane=True,
            )
            self.current_transform = self.fine_result.transform
            self.results.set_transform(self.current_transform)
            self.results.set_metrics(self.fine_result)
            if self.fine_result.global_fitness < 0.5:
                self.panel.set_status(
                    f"精配准完成，但全局 fitness={self.fine_result.global_fitness:.2f} 偏低，"
                    "请检查预览是否重合后再导出。"
                )
            else:
                self.panel.set_status("精配准完成")
            self._refresh_view()
        except Exception as exc:
            QMessageBox.critical(self, "精配准失败", str(exc))

    def _export_result(self) -> None:
        if self.stl_path is None or self.target_points is None or self.sampled_stl_points is None:
            QMessageBox.warning(self, "缺少数据", "请先加载点云和 STL。")
            return
        if not validate_rigid_transform(self.current_transform):
            QMessageBox.warning(self, "位姿无效", "当前变换矩阵不是合法刚体变换。")
            return

        metrics_source = self.fine_result or self.coarse_result
        if metrics_source is not None and metrics_source.global_fitness < 0.5:
            reply = QMessageBox.warning(
                self,
                "配准质量偏低",
                f"全局 fitness={metrics_source.global_fitness:.2f}，"
                f"global rmse={metrics_source.global_rmse_mm:.1f} mm。\n"
                "预览中若 STL 与点云未重合，导出后在仿真中也会错位。仍要导出吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出配准结果",
            str(DEFAULT_RESULT_PATH),
            "JSON (*.json)",
        )
        if not path:
            return
        if metrics_source is None:
            metrics = RegistrationMetrics(
                coarse_method="manual",
                fine_method="none",
                fitness=0.0,
                rmse_mm=0.0,
                source_point_count=len(self.target_points),
                sampled_stl_point_count=len(self.sampled_stl_points),
                duration_ms=0,
            )
        else:
            metrics = RegistrationMetrics(
                coarse_method=self.coarse_result.method if self.coarse_result else "manual",
                fine_method=self.fine_result.method if self.fine_result else "none",
                fitness=metrics_source.fitness,
                rmse_mm=metrics_source.rmse_mm,
                source_point_count=len(self.target_points),
                sampled_stl_point_count=len(self.sampled_stl_points),
                duration_ms=metrics_source.duration_ms,
                global_fitness=metrics_source.global_fitness,
                global_rmse_mm=metrics_source.global_rmse_mm,
            )
        result = WorkpiecePoseResult(
            workpiece_id=self.stl_path.stem,
            workpiece_name=self.stl_path.stem,
            stl_path=self.stl_path,
            transform_4x4=self.current_transform,
            metrics=metrics,
            frame="camera",
            capture_tcp_xyzrpy_mm_deg=self.panel.capture_tcp_values(),
        )
        try:
            out = save_pose_result(result, Path(path))
            self.panel.set_status(f"已导出：{out}")
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))

    def _has_registration_inputs(self) -> bool:
        if self.target_points is None or self.sampled_stl_points is None:
            QMessageBox.warning(self, "缺少数据", "请先加载点云和 STL。")
            return False
        return True

    def _refresh_view(self) -> None:
        self.view.show_scene(self.target_points, self.sampled_stl_points, self.stl_path, self.current_transform)


def _matrix_from_xyzrpy(tx: float, ty: float, tz: float, rx_deg: float, ry_deg: float, rz_deg: float) -> np.ndarray:
    rx, ry, rz = np.deg2rad([rx_deg, ry_deg, rz_deg])
    cx, sx = np.cos(rx), np.sin(rx)
    cy, sy = np.cos(ry), np.sin(ry)
    cz, sz = np.cos(rz), np.sin(rz)
    r_x = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]])
    r_y = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]])
    r_z = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]])
    matrix = np.eye(4, dtype=float)
    matrix[:3, :3] = r_z @ r_y @ r_x
    matrix[:3, 3] = [tx, ty, tz]
    return matrix
