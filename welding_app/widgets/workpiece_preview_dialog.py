from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from welding_app.io.stl_catalog import StlCatalogEntry
from welding_app.widgets.workpiece_geometry_loader import load_workpiece_geometry
from welding_app.views.geometry_view import GeometryView
from welding_app.widgets.workpiece_weld_panel import WorkpieceWeldHighlightBar


class WorkpiecePreviewOverlay(QFrame):
    """工件页内全屏预览层：复用详情 GeometryView，关闭后归还（不用 QDialog，避免误关主窗）。"""

    def __init__(self, host_page: QWidget) -> None:
        super().__init__(host_page)
        self._host_page = host_page
        self._entry: StlCatalogEntry | None = None
        self._geometry_view: GeometryView | None = None
        self._restore_layout: QVBoxLayout | None = None
        self._restore_host: QWidget | None = None
        self._viewport_layout: QVBoxLayout | None = None
        self._saved_min_height = 280
        self._attached = False

        self.setObjectName("workpiecePreviewOverlay")
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        title_bar = QFrame()
        title_bar.setObjectName("workpiecePreviewTitleBar")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(8)

        self._title_label = QLabel()
        self._title_label.setObjectName("workpiecePreviewDialogTitle")
        self._meta_label = QLabel()
        self._meta_label.setObjectName("workpiecePreviewDialogMeta")

        close_btn = QPushButton("关闭")
        close_btn.setObjectName("workpiecePreviewCloseButton")
        close_btn.setFixedHeight(30)
        close_btn.clicked.connect(self.dismiss)

        title_layout.addWidget(self._title_label)
        title_layout.addWidget(self._meta_label, stretch=1)
        title_layout.addWidget(close_btn)
        root.addWidget(title_bar)

        self._weld_bar = WorkpieceWeldHighlightBar(self)
        root.addWidget(self._weld_bar)

        viewport = QFrame()
        viewport.setObjectName("workpiecePreviewViewport")
        self._viewport_layout = QVBoxLayout(viewport)
        self._viewport_layout.setContentsMargins(0, 0, 0, 0)
        root.addWidget(viewport, stretch=1)

    def present(
        self,
        entry: StlCatalogEntry,
        geometry_view: GeometryView,
        restore_layout: QVBoxLayout,
        restore_host: QWidget,
    ) -> None:
        self._entry = entry
        self._geometry_view = geometry_view
        self._restore_layout = restore_layout
        self._restore_host = restore_host
        self._saved_min_height = geometry_view.minimumHeight()

        self._title_label.setText(entry.name)
        self._meta_label.setText(
            f"{entry.format_label} · {entry.category_label} · {entry.size_label} · {entry.modified_label}"
        )

        self._weld_bar.set_context(entry, geometry_view)
        self._attach_geometry_view()
        self._sync_geometry_to_host()
        self.show()
        self.raise_()
        self.setFocus()

        def _deferred_load() -> None:
            if self._entry is None or self._geometry_view is not geometry_view:
                return
            geometry_view.ensure_plotter_ready()
            try:
                load_workpiece_geometry(geometry_view, entry)
                self._weld_bar.reload_welds()
            except Exception as exc:
                geometry_view.logMessage.emit(f"加载工件失败：{exc}", "ERROR")
            if geometry_view._plotter_ready:
                geometry_view.plotter.reset_camera()
                geometry_view.update()

        QTimer.singleShot(0, _deferred_load)

    def dismiss(self) -> None:
        self._weld_bar.shutdown()
        self._detach_geometry_view()
        self.hide()

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._sync_geometry_to_host()
        super().resizeEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
            event.accept()
            return
        super().keyPressEvent(event)

    def _sync_geometry_to_host(self) -> None:
        host = self._host_page
        if host is not None:
            self.setGeometry(host.rect())

    def _attach_geometry_view(self) -> None:
        if self._attached or self._geometry_view is None or self._restore_layout is None:
            return
        self._restore_layout.removeWidget(self._geometry_view)
        assert self._viewport_layout is not None
        assert self._restore_host is not None

        self._geometry_view.setParent(self)
        self._geometry_view.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self._geometry_view.setMinimumSize(400, 300)
        self._viewport_layout.addWidget(self._geometry_view)
        self._attached = True

    def _detach_geometry_view(self) -> None:
        if not self._attached or self._geometry_view is None:
            return
        if self._viewport_layout is not None:
            self._viewport_layout.removeWidget(self._geometry_view)
        if self._restore_host is not None and self._restore_layout is not None:
            self._geometry_view.setParent(self._restore_host)
            self._geometry_view.setMinimumHeight(self._saved_min_height)
            self._restore_layout.addWidget(self._geometry_view)
            if self._geometry_view._plotter_ready:
                self._geometry_view.plotter.reset_camera()
            self._geometry_view.update()
        self._attached = False
