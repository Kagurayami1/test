from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any, Literal

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QLabel,
    QMenu,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

sys.modules.setdefault(
    "vtkmodules.vtkRenderingMatplotlib",
    types.ModuleType("vtkmodules.vtkRenderingMatplotlib"),
)

from welding_app.backend.vision.camera_frame_display import pixmap_from_path
from welding_app.config import (
    GLOBAL_CAMERA_CAPTURE_DEPTH,
    GLOBAL_CAMERA_CAPTURE_GRAY,
    GLOBAL_CAMERA_CAPTURE_RGB,
)
from welding_app.io.pcd import read_pcd
from welding_app.io.stl_catalog import read_stl_mesh_for_display
from welding_app.vtk_support import silence_vtk_output_window

DisplayMode = Literal["point_cloud", "color", "gray", "depth"]

_POINT_CLOUD_COLOR_PRESETS: tuple[tuple[str, str], ...] = (
    ("青色", "#49b6ff"),
    ("绿色", "#37d99e"),
    ("橙色", "#ffb020"),
    ("红色", "#ff6b78"),
    ("白色", "#e8f4fc"),
    ("黄色", "#facc15"),
)


def _resolve_camera_frame_path(mode: DisplayMode) -> Path | None:
    """Return existing capture file path; gray accepts legacy .png from older builds."""
    if mode == "color":
        return GLOBAL_CAMERA_CAPTURE_RGB if GLOBAL_CAMERA_CAPTURE_RGB.is_file() else None
    if mode == "gray":
        if GLOBAL_CAMERA_CAPTURE_GRAY.is_file():
            return GLOBAL_CAMERA_CAPTURE_GRAY
        legacy = GLOBAL_CAMERA_CAPTURE_GRAY.with_suffix(".png")
        return legacy if legacy.is_file() else None
    if mode == "depth":
        return GLOBAL_CAMERA_CAPTURE_DEPTH if GLOBAL_CAMERA_CAPTURE_DEPTH.is_file() else None
    return None


def _import_pyvista() -> tuple[Any, Any]:
    silence_vtk_output_window()
    import pyvista as pv
    from pyvistaqt import QtInteractor

    return pv, QtInteractor


class GeometryView(QWidget):
    """工程几何视图：首次加载点云/STL 时再初始化 PyVista（降低启动内存）。"""

    logMessage = Signal(str, str)

    def __init__(self, *, context_menu_enabled: bool = True) -> None:
        super().__init__()
        self._context_menu_enabled = bool(context_menu_enabled)
        self._plotter_ready = False
        self._plotter_initializing = False
        self._plotter_widget: QWidget | None = None
        self._pv: Any = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._view_stack = QStackedWidget(self)
        layout.addWidget(self._view_stack)

        self._plotter_placeholder = QLabel("3D 视图将在首次加载点云或模型时初始化…")
        self._plotter_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._plotter_placeholder.setStyleSheet(
            "background:#0b0f14; color:#6f8293; font-size:13px; padding:24px;"
        )
        self._plotter_placeholder.setMinimumSize(320, 240)
        self._view_stack.addWidget(self._plotter_placeholder)

        self._image_panel = QWidget(self)
        image_layout = QVBoxLayout(self._image_panel)
        image_layout.setContentsMargins(0, 0, 0, 0)
        self._image_label = QLabel(self._image_panel)
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setStyleSheet("background:#0b0f14; color:#6f8293;")
        self._image_label.setMinimumSize(320, 240)
        image_layout.addWidget(self._image_label)
        self._view_stack.addWidget(self._image_panel)

        if self._context_menu_enabled:
            self._image_panel.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            self._image_panel.customContextMenuRequested.connect(self._on_context_menu)

        self._display_mode: DisplayMode = "point_cloud"
        self._last_pcd_path: Path | None = None
        self._last_stl_path: Path | None = None
        self._last_stl_translation: np.ndarray | None = None
        self._use_pcd_vertex_color = True
        self._point_cloud_solid_color = "#49b6ff"
        self._point_cloud_actor = None
        self._stl_actor = None
        self._trajectory_actor = None
        self._tcp_marker_actor = None
        self._highlight_line_actor = None
        self._all_weld_actors: list = []

    @property
    def plotter(self) -> QWidget:
        self.ensure_plotter_ready()
        assert self._plotter_widget is not None
        return self._plotter_widget

    def ensure_plotter_ready(self) -> None:
        if self._plotter_ready:
            return
        if self._plotter_initializing:
            return

        self._plotter_initializing = True
        try:
            if self._plotter_placeholder is not None:
                self._plotter_placeholder.setText("正在初始化 3D 引擎…")

            pv, QtInteractor = _import_pyvista()
            self._pv = pv
            plotter = QtInteractor(self)
            plotter.set_background("#0b0f14", top="#151b22")
            plotter.enable_trackball_style()
            plotter.add_axes(line_width=2, labels_off=True)
            self._add_reference_floor(plotter, pv)

            placeholder = self._plotter_placeholder
            placeholder_idx = self._view_stack.indexOf(placeholder) if placeholder is not None else 0
            if placeholder_idx < 0:
                placeholder_idx = 0
            if placeholder is not None:
                self._view_stack.removeWidget(placeholder)
                placeholder.deleteLater()
                self._plotter_placeholder = None
            self._view_stack.insertWidget(placeholder_idx, plotter)

            if self._context_menu_enabled:
                plotter.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                plotter.customContextMenuRequested.connect(self._on_context_menu)

            self._plotter_widget = plotter
            self._plotter_ready = True
        finally:
            self._plotter_initializing = False

    def _add_reference_floor(self, plotter: Any, pv: Any) -> None:
        try:
            plotter.add_mesh(
                pv.Plane(center=(0, 0, 0), direction=(0, 0, 1), i_size=2.0, j_size=2.0),
                color="#18202a",
                opacity=0.35,
                pickable=False,
                name="work_floor",
            )
        except Exception:
            pass

    def _context_menu_global_pos(self, pos, sender: QWidget):
        return sender.mapToGlobal(pos)

    def _on_context_menu(self, pos) -> None:
        sender = self.sender()
        if not isinstance(sender, QWidget):
            sender = self._image_panel
        menu = QMenu(self)
        show_cloud = QAction("显示点云", self)
        show_cloud.setCheckable(True)
        show_cloud.setChecked(self._display_mode == "point_cloud")
        show_cloud.triggered.connect(self._show_point_cloud_mode)
        menu.addAction(show_cloud)

        menu.addSeparator()
        for label, mode in (
            ("彩色图", "color"),
            ("灰度图", "gray"),
            ("深度图", "depth"),
        ):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(self._display_mode == mode)
            action.setEnabled(_resolve_camera_frame_path(mode) is not None)
            action.triggered.connect(lambda _checked=False, m=mode: self._show_camera_frame(m))
            menu.addAction(action)

        menu.addSeparator()
        color_menu = menu.addMenu("点云颜色")
        for name, hex_color in _POINT_CLOUD_COLOR_PRESETS:
            preset_action = QAction(name, self)
            preset_action.triggered.connect(
                lambda _checked=False, c=hex_color: self._apply_point_cloud_color(c)
            )
            color_menu.addAction(preset_action)
        custom_action = QAction("自定义颜色…", self)
        custom_action.triggered.connect(self._pick_point_cloud_color)
        color_menu.addAction(custom_action)

        menu.exec(self._context_menu_global_pos(pos, sender))

    def _show_point_cloud_mode(self) -> None:
        if self._last_pcd_path is None:
            self.logMessage.emit("尚未加载采集结果，请先拍照或导入文件。", "WARN")
            return
        self._reload_point_cloud()

    def _show_camera_frame(self, mode: DisplayMode) -> None:
        label_map = {"color": "彩色图", "gray": "灰度图", "depth": "深度图"}
        path = _resolve_camera_frame_path(mode)
        if path is None:
            self.logMessage.emit(
                f"尚未保存{label_map.get(mode, '图像')}，请先使用「拍照并保存点云」。",
                "WARN",
            )
            return
        try:
            self._display_camera_image(path)
            self._display_mode = mode
            self.logMessage.emit(f"已切换为相机{label_map.get(mode, '图像')}", "INFO")
        except Exception as exc:
            self.logMessage.emit(f"加载{label_map.get(mode, '图像')}失败：{exc}", "ERROR")

    def _pick_point_cloud_color(self) -> None:
        initial = QColor(self._point_cloud_solid_color)
        color = QColorDialog.getColor(initial, self, "选择点云颜色")
        if not color.isValid():
            return
        self._apply_point_cloud_color(color.name())

    def _apply_point_cloud_color(self, hex_color: str) -> None:
        self._point_cloud_solid_color = hex_color
        self._use_pcd_vertex_color = False
        if self._last_pcd_path is None:
            self.logMessage.emit("点云颜色已设置，加载点云后生效。", "INFO")
            return
        self._reload_point_cloud()
        self.logMessage.emit("显示颜色已更新。", "INFO")

    def _reload_point_cloud(self) -> None:
        if self._last_pcd_path is None:
            return
        self.load_point_cloud(self._last_pcd_path)

    def _display_camera_image(self, path: Path) -> None:
        pix = pixmap_from_path(path, target_size=self._image_label.size())
        self._image_label.setPixmap(pix)
        self._view_stack.setCurrentWidget(self._image_panel)

    def _show_point_cloud_view(self) -> None:
        if self._plotter_ready:
            self._view_stack.setCurrentWidget(self.plotter)
        elif self._plotter_placeholder is not None:
            self._view_stack.setCurrentWidget(self._plotter_placeholder)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._display_mode in ("color", "gray", "depth"):
            path = _resolve_camera_frame_path(self._display_mode)
            if path is not None and self._image_label.pixmap() is not None:
                try:
                    self._image_label.setPixmap(
                        pixmap_from_path(path, target_size=self._image_label.size())
                    )
                except Exception:
                    pass

    def clear_workpiece_display(self) -> None:
        """切换工件前清除点云、STL 与焊缝叠加，避免多个工件叠在同一视图。"""
        self.clear_highlight_line()
        self.clear_all_weld_overlays()
        if not self._plotter_ready:
            self._point_cloud_actor = None
            self._stl_actor = None
            self._last_pcd_path = None
            self._last_stl_path = None
            return
        for actor_attr in ("_point_cloud_actor", "_stl_actor"):
            actor = getattr(self, actor_attr)
            if actor is not None:
                try:
                    self.plotter.remove_actor(actor)
                except Exception:
                    pass
            setattr(self, actor_attr, None)
        self._last_pcd_path = None
        self._last_stl_path = None
        self._last_stl_translation = None

    def load_point_cloud(self, path: str | Path, *, max_points: int = 600_000) -> None:
        self.ensure_plotter_ready()
        assert self._pv is not None
        self.clear_workpiece_display()
        self._last_pcd_path = Path(path)
        cloud = read_pcd(path, max_points=max_points)
        poly = self._pv.PolyData(cloud.points)
        if self._use_pcd_vertex_color and cloud.colors is not None:
            poly["rgb"] = cloud.colors
            kwargs = {"rgb": True}
        else:
            kwargs = {"color": self._point_cloud_solid_color}

        if self._point_cloud_actor is not None:
            self.plotter.remove_actor(self._point_cloud_actor)
        self._point_cloud_actor = self.plotter.add_points(
            poly,
            point_size=2,
            render_points_as_spheres=False,
            name="point_cloud",
            **kwargs,
        )
        self._display_mode = "point_cloud"
        self._show_point_cloud_view()
        self.plotter.reset_camera()
        self.logMessage.emit("采集结果已加载。", "INFO")

    def load_stl(
        self,
        path: str | Path,
        *,
        translation_mm: np.ndarray | None = None,
    ) -> None:
        self.ensure_plotter_ready()
        assert self._pv is not None
        stl_path = Path(path)
        translation: np.ndarray | None = None
        if translation_mm is not None:
            translation = np.asarray(translation_mm, dtype=np.float64).reshape(3)
        resolved = stl_path.resolve()
        if (
            self._last_stl_path == resolved
            and self._stl_actor is not None
            and (
                self._last_stl_translation is None
                if translation is None
                else (
                    self._last_stl_translation is not None
                    and np.allclose(self._last_stl_translation, translation)
                )
            )
        ):
            self._show_point_cloud_view()
            self.plotter.reset_camera()
            return
        self.clear_workpiece_display()
        mesh = read_stl_mesh_for_display(stl_path)
        if translation is not None:
            mesh = mesh.copy()
            mesh.points = np.asarray(mesh.points, dtype=np.float64) + translation
        if self._stl_actor is not None:
            self.plotter.remove_actor(self._stl_actor)
        self._stl_actor = self.plotter.add_mesh(
            mesh,
            color="#9ca3af",
            opacity=0.72,
            smooth_shading=True,
            show_edges=False,
            name="stl_model",
        )
        self._last_stl_path = resolved
        self._last_stl_translation = translation
        self._show_point_cloud_view()
        self.plotter.reset_camera()
        if translation is not None:
            self.logMessage.emit(
                f"工件模型已加载：{stl_path.name}",
                "INFO",
            )
        else:
            self.logMessage.emit(f"工件模型已加载：{stl_path.name}", "INFO")

    def clear_all_weld_overlays(self) -> None:
        if not self._plotter_ready:
            self._all_weld_actors.clear()
            return
        for actor in self._all_weld_actors:
            try:
                self.plotter.remove_actor(actor)
            except Exception:
                pass
        self._all_weld_actors.clear()

    def highlight_welds(
        self,
        polylines: list[np.ndarray],
        *,
        color: str = "#ffcc00",
        line_width: int = 10,
    ) -> None:
        """同时显示多条焊缝折线（用于核对与点云是否对齐）。"""
        if not polylines:
            return
        self.ensure_plotter_ready()
        assert self._pv is not None
        self.clear_highlight_line()
        self.clear_all_weld_overlays()
        for index, pts in enumerate(polylines):
            pts = np.asarray(pts, dtype=np.float64)
            if pts.shape[0] < 2:
                continue
            poly = self._pv.PolyData(pts)
            if pts.shape[0] == 2:
                poly.lines = np.array([2, 0, 1], dtype=np.int64)
            else:
                line_cells = np.hstack([[pts.shape[0]], np.arange(pts.shape[0], dtype=np.int64)])
                poly.lines = line_cells
            actor = self.plotter.add_mesh(
                poly,
                color=color,
                line_width=line_width,
                render_lines_as_tubes=True,
                name=f"weld_overlay_{index}",
            )
            self._all_weld_actors.append(actor)
        self._show_point_cloud_view()
        self.plotter.render()
        self.logMessage.emit(f"已显示 {len(self._all_weld_actors)} 条焊缝", "INFO")

    def highlight_polyline(
        self,
        points: np.ndarray,
        *,
        color: str = "#ff4d6d",
        line_width: int = 10,
        name: str = "highlight_line",
        focus_camera: bool = False,
    ) -> None:
        """高亮一条 3D 折线（焊缝，数据来自 .welds.json）。"""
        pts = np.asarray(points, dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] != 3 or pts.shape[0] < 2:
            self.logMessage.emit("高亮折线至少需要 2 个三维点", "WARN")
            return

        self.ensure_plotter_ready()
        assert self._pv is not None
        self.clear_all_weld_overlays()
        self.clear_highlight_line()

        poly = self._pv.PolyData(pts)
        if pts.shape[0] == 2:
            poly.lines = np.array([2, 0, 1], dtype=np.int64)
        else:
            line_cells = np.hstack([[pts.shape[0]], np.arange(pts.shape[0], dtype=np.int64)])
            poly.lines = line_cells

        self._highlight_line_actor = self.plotter.add_mesh(
            poly,
            color=color,
            line_width=line_width,
            render_lines_as_tubes=True,
            name=name,
        )
        self._show_point_cloud_view()
        if focus_camera:
            self.plotter.reset_camera()
        self.plotter.render()
        self.logMessage.emit(f"已高亮折线：{pts.shape[0]} 个点", "INFO")

    def clear_highlight_line(self) -> None:
        if self._plotter_ready and self._highlight_line_actor is not None:
            try:
                self.plotter.remove_actor(self._highlight_line_actor)
            except Exception:
                pass
        self._highlight_line_actor = None

    def show_tcp_trajectory(self, points: np.ndarray) -> None:
        if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2:
            self.logMessage.emit("TCP 轨迹点不足，无法显示", "WARN")
            return

        self.ensure_plotter_ready()
        assert self._pv is not None
        poly = self._pv.PolyData(points)
        lines = np.hstack([[len(points)], np.arange(len(points), dtype=np.int64)])
        poly.lines = lines

        if self._trajectory_actor is not None:
            self.plotter.remove_actor(self._trajectory_actor)
        if self._tcp_marker_actor is not None:
            self.plotter.remove_actor(self._tcp_marker_actor)

        self._trajectory_actor = self.plotter.add_mesh(
            poly,
            color="#ffb020",
            line_width=5,
            render_lines_as_tubes=True,
            name="tcp_trajectory",
        )
        self._tcp_marker_actor = self.plotter.add_mesh(
            self._pv.Sphere(radius=0.015, center=points[-1]),
            color="#22d3ee",
            name="tcp_marker",
        )
        self._show_point_cloud_view()
        self.plotter.reset_camera()
        self.logMessage.emit(f"已显示 TCP 轨迹：{len(points)} 个点", "INFO")

    def clear_scene(self) -> None:
        if self._plotter_ready:
            for actor in [
                self._point_cloud_actor,
                self._stl_actor,
                self._trajectory_actor,
                self._tcp_marker_actor,
                self._highlight_line_actor,
            ]:
                if actor is not None:
                    try:
                        self.plotter.remove_actor(actor)
                    except Exception:
                        pass
        self._point_cloud_actor = None
        self._stl_actor = None
        self._trajectory_actor = None
        self._tcp_marker_actor = None
        self._highlight_line_actor = None
        self.clear_all_weld_overlays()
        self._last_pcd_path = None
        self._last_stl_path = None
        self._display_mode = "point_cloud"
        self._image_label.clear()
        self._show_point_cloud_view()
        self.logMessage.emit("工程几何视图已清空", "INFO")
