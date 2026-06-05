"""大窗口预览：焊缝高亮（仅 *.welds.json，不从 STL 网格提取边）。"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from pathlib import Path

from welding_app.io.stl_catalog import StlCatalogEntry
from welding_app.io.welds_catalog import (
    WeldSeamDef,
    format_polyline_length,
    load_welds_for_workpiece,
    welds_json_path_for_workpiece,
)
from welding_app.widgets.workpiece_geometry_loader import load_workpiece_geometry
from welding_app.views.geometry_view import GeometryView


class WorkpieceWeldHighlightBar(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("workpiecePreviewWeldBar")
        self._geometry_view: GeometryView | None = None
        self._entry: StlCatalogEntry | None = None
        self._welds: list[WeldSeamDef] = []
        self._weld_index = 0
        self._loaded_workpiece: Path | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("焊缝"))
        self._weld_combo = QComboBox()
        self._weld_combo.setObjectName("workpieceWeldCombo")
        self._weld_combo.setMinimumWidth(200)
        row.addWidget(self._weld_combo, stretch=1)
        self._highlight_btn = QPushButton("高亮焊缝")
        self._highlight_btn.setObjectName("workpieceToolbarButton")
        self._highlight_btn.clicked.connect(self._highlight_selected_weld)
        row.addWidget(self._highlight_btn)
        self._next_btn = QPushButton("下一条")
        self._next_btn.setObjectName("workpieceToolbarButton")
        self._next_btn.clicked.connect(self._highlight_next_weld)
        row.addWidget(self._next_btn)
        self._show_all_btn = QPushButton("显示全部")
        self._show_all_btn.setObjectName("workpieceToolbarButton")
        self._show_all_btn.clicked.connect(self._show_all_welds)
        row.addWidget(self._show_all_btn)
        self._clear_btn = QPushButton("清除")
        self._clear_btn.setObjectName("workpieceToolbarButton")
        self._clear_btn.clicked.connect(self._clear_highlight)
        row.addWidget(self._clear_btn)
        layout.addLayout(row)

        self._hint = QLabel("加载同主名的 .welds.json 后可按焊缝 ID 高亮")
        self._hint.setObjectName("workpieceInfoSub")
        self._hint.setWordWrap(True)
        layout.addWidget(self._hint)

    def set_context(self, entry: StlCatalogEntry | None, geometry_view: GeometryView | None) -> None:
        self._entry = entry
        self._geometry_view = geometry_view
        self.reset()

    def reset(self) -> None:
        self._welds = []
        self._weld_index = 0
        self._loaded_workpiece = None
        self._weld_combo.clear()
        self.setEnabled(False)
        if self._geometry_view is not None:
            self._geometry_view.clear_highlight_line()
            self._geometry_view.clear_all_weld_overlays()
        self._hint.setText("加载同主名的 .welds.json 后可按焊缝 ID 高亮")

    def shutdown(self) -> None:
        self.reset()
        self.set_context(None, None)

    def reload_welds(self) -> bool:
        if self._entry is None:
            return False
        seams = load_welds_for_workpiece(self._entry.path)
        self._welds = list(seams or [])
        self._weld_combo.clear()
        if not self._welds:
            self.setEnabled(False)
            json_name = welds_json_path_for_workpiece(self._entry.path).name
            self._hint.setText(f"未找到焊缝文件：{json_name}")
            return False
        for seam in self._welds:
            self._weld_combo.addItem(seam.label, seam.weld_id)
        self.setEnabled(True)
        self._hint.setText(f"已加载 {len(self._welds)} 条焊缝，可选 ID 高亮")
        view = self._geometry_view
        if view is not None:
            view.logMessage.emit(f"已加载焊缝数据：{len(self._welds)} 条", "INFO")
        return True

    def _prepare(self) -> bool:
        if self._entry is None or self._geometry_view is None:
            return False
        view = self._geometry_view
        if not view._plotter_ready:
            view.ensure_plotter_ready()
        path = self._entry.path.resolve()
        if self._loaded_workpiece != path:
            try:
                load_workpiece_geometry(view, self._entry)
            except Exception as exc:
                view.logMessage.emit(f"加载工件失败：{exc}", "ERROR")
                return False
            self._loaded_workpiece = path
            self._welds = []
        if self._welds:
            return True
        return self.reload_welds()

    def _highlight_at_index(self, index: int, *, source: str) -> None:
        if not self._welds or self._geometry_view is None:
            return
        index = int(index) % len(self._welds)
        self._weld_index = index
        seam = self._welds[index]
        self._geometry_view.highlight_polyline(
            seam.points,
            color="#ff4d6d",
            line_width=12,
            focus_camera=False,
        )
        self._weld_combo.setCurrentIndex(index)
        length_label = format_polyline_length(seam.points, unit=seam.unit)
        self._hint.setText(
            f"已高亮 {seam.weld_id}（{index + 1}/{len(self._welds)}，长约 {length_label}，{source}）"
        )

    def _highlight_selected_weld(self) -> None:
        if not self._prepare():
            return
        self._highlight_at_index(self._weld_combo.currentIndex(), source="选择")

    def _highlight_next_weld(self) -> None:
        if not self._prepare():
            return
        index = self._weld_index % len(self._welds)
        self._highlight_at_index(index, source="下一条")
        self._weld_index = (index + 1) % len(self._welds)

    def _show_all_welds(self) -> None:
        if not self._prepare():
            return
        view = self._geometry_view
        assert view is not None
        view.highlight_welds([s.points for s in self._welds], color="#ffcc00", line_width=10)
        view.plotter.reset_camera()
        self._hint.setText(f"已显示全部 {len(self._welds)} 条焊缝（黄色）")

    def _clear_highlight(self) -> None:
        if self._geometry_view is not None:
            self._geometry_view.clear_highlight_line()
            self._geometry_view.clear_all_weld_overlays()
        self._hint.setText("已清除焊缝高亮")
