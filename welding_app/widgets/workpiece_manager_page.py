from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from welding_app.config import WORKPIECE_STL_DIR, WORKPIECE_STL_THUMB_CACHE
from welding_app.io.stl_catalog import (
    StlCatalogEntry,
    build_category_tree,
    catalog_directory_signature,
    import_stl_to_catalog,
    is_thumbnail_cache_valid,
    remove_workpiece_entry,
    rename_workpiece_entry,
    scan_stl_directory,
    validate_workpiece_stem,
)
from welding_app.io.workpiece_geometry import load_workpiece_geometry
from welding_app.views.geometry_view import GeometryView
from welding_app.widgets.stl_thumbnail_worker import StlThumbnailRunnable, StlThumbnailSignals
from welding_app.widgets.workpiece_preview_dialog import WorkpiecePreviewOverlay


@dataclass
class _CategoryFilter:
    all_items: bool = True
    category: str | None = None
    subcategory: str | None = None


def _placeholder_thumbnail(width: int, height: int, text: str = "STL") -> QPixmap:
    pix = QPixmap(width, height)
    pix.fill(QColor("#0d141c"))
    painter = QPainter(pix)
    painter.setPen(QColor("#4a6278"))
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, text)
    painter.end()
    return pix


class WorkpieceCard(QFrame):
    clicked = Signal(object)
    doubleClicked = Signal(object)

    def __init__(self, entry: StlCatalogEntry, thumb: QPixmap, *, selected: bool = False) -> None:
        super().__init__()
        self.entry = entry
        self.setObjectName("workpieceCardSelected" if selected else "workpieceCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(200, 248)
        self.setMaximumHeight(260)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        thumb_box = QFrame()
        thumb_box.setObjectName("workpieceThumbBox")
        thumb_layout = QVBoxLayout(thumb_box)
        thumb_layout.setContentsMargins(0, 0, 0, 0)
        self._thumb_label = QLabel()
        self._thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_thumbnail(thumb)
        thumb_layout.addWidget(self._thumb_label)
        layout.addWidget(thumb_box)

        title = QLabel(entry.name)
        title.setObjectName("workpieceCardTitle")
        title.setWordWrap(True)
        layout.addWidget(title)

        meta = QLabel(f"{entry.format_label} · {entry.category_label} · {entry.size_label}")
        meta.setObjectName("workpieceCardMeta")
        layout.addWidget(meta)

        foot = QHBoxLayout()
        date_lab = QLabel(entry.modified_label)
        date_lab.setObjectName("workpieceCardDate")
        status = QLabel("● 可用")
        status.setObjectName("workpieceCardStatus")
        foot.addWidget(date_lab)
        foot.addStretch(1)
        foot.addWidget(status)
        layout.addLayout(foot)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.entry)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.doubleClicked.emit(self.entry)
        super().mouseDoubleClickEvent(event)

    def set_thumbnail(self, thumb: QPixmap) -> None:
        self._thumb_label.setPixmap(
            thumb.scaled(220, 130, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )


class WorkpieceManagerPage(QWidget):
    """工件管理：resources/stl 二级分类 + 同步列表 + 卡片网格预览。"""

    @property
    def detail_geometry_view(self) -> GeometryView:
        return self._detail_geometry_view

    def __init__(self, geometry_view: GeometryView | None = None) -> None:
        super().__init__()
        self.setObjectName("pageShell")
        self._detail_geometry_view = geometry_view or GeometryView(context_menu_enabled=False)
        self._entries: list[StlCatalogEntry] = []
        self._cards: list[WorkpieceCard] = []
        self._selected: StlCatalogEntry | None = None
        self._category_filter = _CategoryFilter()
        self._category_buttons: list[QPushButton] = []
        self._catalog_signature: tuple[int, float] | None = None
        self._card_by_path: dict[str, WorkpieceCard] = {}
        self._thumb_epoch = 0
        self._pending_thumb_paths: set[str] = set()
        self._thumb_signals = StlThumbnailSignals()
        self._thumb_signals.finished.connect(self._on_thumbnail_finished)
        self._thumb_signals.failed.connect(self._on_thumbnail_failed)
        self._thumb_pool = QThreadPool(self)
        self._thumb_pool.setMaxThreadCount(1)
        self._catalog_activated = False
        self._preview_gen = 0
        self._grid_host: QWidget | None = None
        self._THUMB_JOBS_PER_REFRESH = 8

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_sidebar())

        center_shell = QFrame()
        center_shell.setObjectName("workpieceCenterShell")
        center_layout = QVBoxLayout(center_shell)
        center_layout.setContentsMargins(16, 14, 12, 14)
        center_layout.setSpacing(12)
        center_layout.addWidget(self._build_toolbar())
        center_layout.addWidget(self._build_grid_area(), stretch=1)
        center_layout.addWidget(self._build_footer())
        root.addWidget(center_shell, stretch=1)

        self._detail_panel = self._build_detail_panel()
        self._detail_panel.hide()
        root.addWidget(self._detail_panel)

        self._preview_overlay = WorkpiecePreviewOverlay(self)
        self._preview_overlay.hide()

    def on_page_activated(self) -> None:
        """首次进入工件页时再扫描目录，避免拖慢启动与其它页切换。"""
        if not self._catalog_activated:
            self._catalog_activated = True
            QTimer.singleShot(0, self.refresh_catalog)
            return
        self._maybe_refresh_catalog()

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("workpieceSidebar")
        sidebar.setFixedWidth(240)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 16, 12, 14)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.addWidget(QLabel("📦"))
        head.itemAt(0).widget().setStyleSheet("font-size:18px;")
        head_title = QLabel("工件管理")
        head_title.setObjectName("workpieceSidebarTitle")
        head.addWidget(head_title)
        head.addStretch(1)
        layout.addLayout(head)

        nav_btn = QPushButton("  工件列表")
        nav_btn.setObjectName("workpieceNavActive")
        nav_btn.setEnabled(False)
        layout.addWidget(nav_btn)

        layout.addWidget(self._section_label("分类"))

        cat_scroll = QScrollArea()
        cat_scroll.setObjectName("workpieceCategoryScroll")
        cat_scroll.setWidgetResizable(True)
        cat_scroll.setFrameShape(QFrame.Shape.NoFrame)
        cat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._category_host = QWidget()
        self._category_layout = QVBoxLayout(self._category_host)
        self._category_layout.setContentsMargins(0, 0, 0, 0)
        self._category_layout.setSpacing(4)
        cat_scroll.setWidget(self._category_host)
        cat_scroll.setMaximumHeight(220)
        layout.addWidget(cat_scroll)

        self._category_btn_group = QButtonGroup(self)
        self._category_btn_group.setExclusive(True)

        layout.addWidget(self._section_label("工件列表"))

        self._file_list = QListWidget()
        self._file_list.setObjectName("workpieceFileList")
        self._file_list.currentItemChanged.connect(self._on_file_list_changed)
        layout.addWidget(self._file_list, stretch=1)

        return sidebar

    @staticmethod
    def _section_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("workpieceSidebarSection")
        return label

    def _build_toolbar(self) -> QWidget:
        bar = QWidget()
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        row1 = QHBoxLayout()
        self._main_title = QLabel("工件列表")
        self._main_title.setObjectName("workpieceMainTitle")
        row1.addWidget(self._main_title)
        row1.addStretch(1)
        self._add_btn = QPushButton("＋  新增")
        self._add_btn.setObjectName("workpieceToolbarButton")
        self._add_btn.clicked.connect(self._on_add_workpieces)
        row1.addWidget(self._add_btn)
        self._rename_btn = QPushButton("✎  重命名")
        self._rename_btn.setObjectName("workpieceToolbarButton")
        self._rename_btn.setEnabled(False)
        self._rename_btn.clicked.connect(self._on_rename_workpiece)
        row1.addWidget(self._rename_btn)
        self._delete_btn = QPushButton("🗑  删除")
        self._delete_btn.setObjectName("workpieceToolbarButton")
        self._delete_btn.setEnabled(False)
        self._delete_btn.clicked.connect(self._on_delete_workpiece)
        row1.addWidget(self._delete_btn)
        refresh_btn = QPushButton("↻  刷新")
        refresh_btn.setObjectName("workpieceToolbarButton")
        refresh_btn.clicked.connect(lambda: self.refresh_catalog(force=True))
        row1.addWidget(refresh_btn)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self._search_edit = QLineEdit()
        self._search_edit.setObjectName("workpieceSearchEdit")
        self._search_edit.setPlaceholderText("搜索工件名称、文件名…")
        self._search_edit.textChanged.connect(self._apply_filter)
        row2.addWidget(self._search_edit, stretch=1)
        layout.addLayout(row2)
        return bar

    def _build_grid_area(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setObjectName("workpieceScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        self._grid_host = host
        self._grid = QGridLayout(host)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(14)
        scroll.setWidget(host)
        return scroll

    def _build_footer(self) -> QWidget:
        foot = QWidget()
        layout = QHBoxLayout(foot)
        layout.setContentsMargins(0, 0, 0, 0)
        self._count_label = QLabel("共 0 个工件")
        self._count_label.setObjectName("workpieceFooterLabel")
        layout.addWidget(self._count_label)
        layout.addStretch(1)
        return foot

    def _build_detail_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("workpieceDetailPanel")
        panel.setFixedWidth(380)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        self._detail_title = QLabel("—")
        self._detail_title.setObjectName("workpieceDetailTitle")
        close_btn = QPushButton("✕")
        close_btn.setObjectName("workpieceCloseButton")
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self._close_detail)
        header.addWidget(self._detail_title, stretch=1)
        header.addWidget(close_btn)
        layout.addLayout(header)

        self._detail_preview_box = QFrame()
        self._detail_preview_box.setObjectName("workpiecePreviewBox")
        preview_box = self._detail_preview_box
        self._detail_preview_layout = QVBoxLayout(preview_box)
        self._detail_preview_layout.setContentsMargins(0, 0, 0, 0)
        self._detail_geometry_view.setMinimumHeight(280)
        self._detail_preview_layout.addWidget(self._detail_geometry_view)
        layout.addWidget(preview_box, stretch=1)

        info = QFrame()
        info.setObjectName("workpieceInfoCard")
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(12, 12, 12, 12)
        info_layout.setSpacing(6)
        self._info_name = QLabel()
        self._info_name.setObjectName("workpieceInfoLine")
        self._info_path = QLabel()
        self._info_path.setObjectName("workpieceInfoSub")
        self._info_path.setWordWrap(True)
        self._info_size = QLabel()
        self._info_size.setObjectName("workpieceInfoSub")
        self._info_time = QLabel()
        self._info_time.setObjectName("workpieceInfoSub")
        info_layout.addWidget(self._info_name)
        info_layout.addWidget(self._info_path)
        info_layout.addWidget(self._info_size)
        info_layout.addWidget(self._info_time)
        layout.addWidget(info)

        action_row = QHBoxLayout()
        detail_rename_btn = QPushButton("重命名")
        detail_rename_btn.setObjectName("workpieceToolbarButton")
        detail_rename_btn.clicked.connect(self._on_rename_workpiece)
        detail_delete_btn = QPushButton("删除")
        detail_delete_btn.setObjectName("workpieceToolbarButton")
        detail_delete_btn.clicked.connect(self._on_delete_workpiece)
        action_row.addWidget(detail_rename_btn)
        action_row.addWidget(detail_delete_btn)
        action_row.addStretch(1)
        layout.addLayout(action_row)

        preview_btn = QPushButton("大窗口预览")
        preview_btn.setObjectName("workpiecePrimaryButton")
        preview_btn.clicked.connect(self._open_preview_dialog)
        layout.addWidget(preview_btn)
        return panel

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._preview_overlay.isVisible():
            self._preview_overlay.setGeometry(self.rect())

    def _maybe_refresh_catalog(self) -> None:
        WORKPIECE_STL_DIR.mkdir(parents=True, exist_ok=True)
        signature = catalog_directory_signature(WORKPIECE_STL_DIR)
        if self._entries and signature == self._catalog_signature:
            return
        self.refresh_catalog()

    def refresh_catalog(self, *, force: bool = False) -> None:
        WORKPIECE_STL_DIR.mkdir(parents=True, exist_ok=True)
        WORKPIECE_STL_THUMB_CACHE.mkdir(parents=True, exist_ok=True)
        signature = catalog_directory_signature(WORKPIECE_STL_DIR)
        if not force and self._entries and signature == self._catalog_signature:
            self._apply_filter()
            return
        self._thumb_epoch += 1
        self._pending_thumb_paths.clear()
        self._entries = scan_stl_directory(WORKPIECE_STL_DIR)
        self._catalog_signature = signature
        self._rebuild_category_tree()
        self._apply_filter()

    def _clear_category_buttons(self) -> None:
        while self._category_layout.count():
            item = self._category_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for btn in self._category_buttons:
            self._category_btn_group.removeButton(btn)
        self._category_buttons.clear()

    def _add_category_button(
        self,
        text: str,
        *,
        level: int,
        filter_state: _CategoryFilter,
    ) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("workpieceSidebarSubItem" if level > 0 else "workpieceSidebarItem")
        btn.setCheckable(True)
        btn.setProperty("navLevel", level)
        if level > 0:
            btn.setStyleSheet("padding-left: 22px;")
        btn.clicked.connect(lambda _checked=False, f=filter_state: self._set_category_filter(f))
        self._category_btn_group.addButton(btn)
        self._category_layout.addWidget(btn)
        self._category_buttons.append(btn)
        return btn

    def _rebuild_category_tree(self) -> None:
        self._clear_category_buttons()
        tree = build_category_tree(self._entries)
        all_filter = _CategoryFilter(all_items=True)
        all_btn = self._add_category_button(f"全部工件  {len(self._entries)}", level=0, filter_state=all_filter)
        all_btn.setChecked(True)
        self._category_filter = all_filter

        for node in tree:
            cat_filter = _CategoryFilter(category=node.name, subcategory=None)
            self._add_category_button(
                f"{node.name}  {node.count}",
                level=0,
                filter_state=cat_filter,
            )
            if not node.children:
                continue
            for child in node.children:
                sub_filter = _CategoryFilter(category=node.name, subcategory=child.name)
                self._add_category_button(
                    f"└ {child.name}  {child.count}",
                    level=1,
                    filter_state=sub_filter,
                )
        self._category_layout.addStretch(1)

    def _set_category_filter(self, state: _CategoryFilter) -> None:
        self._category_filter = state
        if state.all_items:
            self._main_title.setText("工件列表")
        elif state.subcategory:
            self._main_title.setText(f"{state.category} / {state.subcategory}")
        else:
            self._main_title.setText(state.category or "工件列表")
        self._apply_filter()

    def _entries_for_category(self) -> list[StlCatalogEntry]:
        f = self._category_filter
        if f.all_items:
            return list(self._entries)
        result: list[StlCatalogEntry] = []
        for entry in self._entries:
            if f.category and entry.category != f.category:
                continue
            if f.subcategory is not None and entry.subcategory != f.subcategory:
                continue
            result.append(entry)
        return result

    def _apply_filter(self) -> None:
        query = self._search_edit.text().strip().lower()
        base = self._entries_for_category()
        filtered = [
            entry
            for entry in base
            if not query
            or query in entry.name.lower()
            or query in entry.path.name.lower()
            or query in entry.category.lower()
            or query in entry.subcategory.lower()
        ]
        self._rebuild_file_list(filtered)
        self._rebuild_grid(filtered)
        self._count_label.setText(f"共 {len(filtered)} 个工件")

    def _rebuild_file_list(self, entries: list[StlCatalogEntry]) -> None:
        self._file_list.blockSignals(True)
        self._file_list.clear()
        for entry in entries:
            item = QListWidgetItem(entry.name)
            item.setData(Qt.ItemDataRole.UserRole, str(entry.path))
            item.setToolTip(str(entry.path))
            self._file_list.addItem(item)
            if self._selected is not None and self._selected.path == entry.path:
                self._file_list.setCurrentItem(item)
        if self._file_list.count() == 0:
            empty = QListWidgetItem("（无匹配工件）")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self._file_list.addItem(empty)
        self._file_list.blockSignals(False)

    def _on_file_list_changed(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if current is None or not (current.flags() & Qt.ItemFlag.ItemIsSelectable):
            return
        path_str = current.data(Qt.ItemDataRole.UserRole)
        if not path_str:
            return
        entry = next((e for e in self._entries if str(e.path) == path_str), None)
        if entry is not None:
            self._select_entry(entry, from_list=True)

    def _rebuild_grid(self, entries: list[StlCatalogEntry]) -> None:
        if self._grid_host is not None:
            self._grid_host.setUpdatesEnabled(False)
        try:
            self._rebuild_grid_impl(entries)
        finally:
            if self._grid_host is not None:
                self._grid_host.setUpdatesEnabled(True)
                self._grid_host.update()

    def _rebuild_grid_impl(self, entries: list[StlCatalogEntry]) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards.clear()
        self._card_by_path.clear()

        if not entries:
            empty = QLabel(f"暂无工件\n请将 .stl 或 .pcd 放入：\n{WORKPIECE_STL_DIR}")
            empty.setObjectName("workpieceEmptyLabel")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setWordWrap(True)
            self._grid.addWidget(empty, 0, 0, 1, 4)
            return

        columns = 4
        for index, entry in enumerate(entries):
            thumb = self._pixmap_from_thumb_cache(entry)
            selected = self._selected is not None and self._selected.path == entry.path
            card = WorkpieceCard(entry, thumb, selected=selected)
            card.clicked.connect(self._on_card_clicked)
            card.doubleClicked.connect(self._on_card_double_clicked)
            row, col = divmod(index, columns)
            self._grid.addWidget(card, row, col)
            self._cards.append(card)
            self._card_by_path[str(entry.path)] = card

        self._enqueue_thumbnail_jobs(entries)

    def _pixmap_from_thumb_cache(self, entry: StlCatalogEntry) -> QPixmap:
        if entry.kind == "pcd":
            return _placeholder_thumbnail(220, 130, "PCD")
        if is_thumbnail_cache_valid(entry, WORKPIECE_STL_THUMB_CACHE):
            cache_path = entry.thumb_cache_path(WORKPIECE_STL_THUMB_CACHE)
            pix = QPixmap(str(cache_path))
            if not pix.isNull():
                return pix
        return _placeholder_thumbnail(220, 130, entry.name[:10])

    def _enqueue_thumbnail_jobs(self, entries: list[StlCatalogEntry]) -> None:
        epoch = self._thumb_epoch
        scheduled = 0
        for entry in entries:
            if scheduled >= self._THUMB_JOBS_PER_REFRESH:
                break
            if entry.kind == "pcd":
                continue
            if is_thumbnail_cache_valid(entry, WORKPIECE_STL_THUMB_CACHE):
                continue
            path_key = str(entry.path)
            if path_key in self._pending_thumb_paths:
                continue
            self._pending_thumb_paths.add(path_key)
            scheduled += 1
            self._thumb_pool.start(
                StlThumbnailRunnable(
                    self._thumb_signals,
                    entry=entry,
                    epoch=epoch,
                )
            )

    def _on_thumbnail_finished(self, stl_path: str, cache_path: str, epoch: int) -> None:
        self._pending_thumb_paths.discard(stl_path)
        if epoch != self._thumb_epoch:
            return
        card = self._card_by_path.get(stl_path)
        if card is None:
            return
        pix = QPixmap(cache_path)
        if not pix.isNull():
            card.set_thumbnail(pix)

    def _on_thumbnail_failed(self, stl_path: str, epoch: int) -> None:
        self._pending_thumb_paths.discard(stl_path)
        if epoch != self._thumb_epoch:
            return

    def _on_card_clicked(self, entry: StlCatalogEntry) -> None:
        self._select_entry(entry)

    def _on_card_double_clicked(self, entry: StlCatalogEntry) -> None:
        self._select_entry(entry)
        self._open_preview_dialog()

    def _update_crud_buttons(self) -> None:
        enabled = self._selected is not None
        self._rename_btn.setEnabled(enabled)
        self._delete_btn.setEnabled(enabled)

    def _on_add_workpieces(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "导入 STL 工件",
            "",
            "STL 模型 (*.stl *.STL)",
        )
        if not paths:
            return
        f = self._category_filter
        category = "未分类" if f.all_items else (f.category or "未分类")
        subcategory = None if f.all_items else f.subcategory
        last_entry: StlCatalogEntry | None = None
        errors: list[str] = []
        for path_str in paths:
            try:
                dest = import_stl_to_catalog(
                    Path(path_str),
                    WORKPIECE_STL_DIR,
                    category=category,
                    subcategory=subcategory,
                )
                last_entry = next(
                    (e for e in scan_stl_directory(WORKPIECE_STL_DIR) if e.path == dest),
                    None,
                )
            except Exception as exc:
                errors.append(f"{Path(path_str).name}: {exc}")
        self.refresh_catalog(force=True)
        if last_entry is not None:
            self._select_entry(last_entry)
        if errors:
            QMessageBox.warning(self, "部分导入失败", "\n".join(errors))
        elif paths:
            ok_count = len(paths) - len(errors)
            QMessageBox.information(self, "导入完成", f"已成功导入 {ok_count} 个工件。")

    def _on_rename_workpiece(self) -> None:
        if self._selected is None:
            return
        new_name, ok = QInputDialog.getText(
            self,
            "重命名工件",
            "新名称（不含扩展名）：",
            text=self._selected.name,
        )
        if not ok:
            return
        err = validate_workpiece_stem(new_name)
        if err:
            QMessageBox.warning(self, "重命名失败", err)
            return
        try:
            new_path = rename_workpiece_entry(
                self._selected,
                new_name.strip(),
                thumb_cache_root=WORKPIECE_STL_THUMB_CACHE,
            )
        except Exception as exc:
            QMessageBox.warning(self, "重命名失败", str(exc))
            return
        self.refresh_catalog(force=True)
        refreshed = next(
            (e for e in self._entries if e.path.resolve() == new_path),
            None,
        )
        if refreshed is not None:
            self._select_entry(refreshed)

    def _on_delete_workpiece(self) -> None:
        if self._selected is None:
            return
        answer = QMessageBox.question(
            self,
            "删除工件",
            f"确定删除「{self._selected.name}」？\n将同时删除同目录下的焊缝 JSON（若有）。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            remove_workpiece_entry(self._selected, thumb_cache_root=WORKPIECE_STL_THUMB_CACHE)
        except Exception as exc:
            QMessageBox.warning(self, "删除失败", str(exc))
            return
        self._detail_geometry_view.clear_workpiece_display()
        self._close_detail()
        self.refresh_catalog(force=True)

    def _select_entry(self, entry: StlCatalogEntry, *, from_list: bool = False) -> None:
        self._selected = entry
        self._update_crud_buttons()
        if not from_list:
            for row in range(self._file_list.count()):
                item = self._file_list.item(row)
                if item and item.data(Qt.ItemDataRole.UserRole) == str(entry.path):
                    self._file_list.blockSignals(True)
                    self._file_list.setCurrentRow(row)
                    self._file_list.blockSignals(False)
                    break
        for card in self._cards:
            is_sel = card.entry.path == entry.path
            card.setObjectName("workpieceCardSelected" if is_sel else "workpieceCard")
            card.style().unpolish(card)
            card.style().polish(card)
        self._show_detail(entry)

    def _show_detail(self, entry: StlCatalogEntry) -> None:
        self._detail_panel.show()
        self._detail_title.setText(entry.name)
        self._info_name.setText(f"工件名称：{entry.name}")
        self._info_path.setText(f"文件路径：{entry.path}")
        self._info_size.setText(f"格式：{entry.format_label} · {entry.category_label} · {entry.size_label}")
        self._info_time.setText(f"修改时间：{entry.modified_label}")
        self._load_detail_preview(entry)

    def _load_detail_preview(self, entry: StlCatalogEntry) -> None:
        self._preview_gen += 1
        generation = self._preview_gen
        self._detail_geometry_view.clear_workpiece_display()

        def _run() -> None:
            if generation != self._preview_gen:
                return
            try:
                load_workpiece_geometry(self._detail_geometry_view, entry)
            except Exception as exc:
                self._detail_geometry_view.logMessage.emit(f"加载工件失败：{exc}", "ERROR")

        QTimer.singleShot(0, _run)

    def _open_preview_dialog(self) -> None:
        if self._selected is None:
            return
        if self._preview_overlay.isVisible():
            self._preview_overlay.dismiss()
        self._preview_overlay.present(
            self._selected,
            self._detail_geometry_view,
            self._detail_preview_layout,
            self._detail_preview_box,
        )

    def _close_detail(self) -> None:
        self._detail_panel.hide()
        self._selected = None
        self._update_crud_buttons()
        self._file_list.clearSelection()
        for card in self._cards:
            card.setObjectName("workpieceCard")
            card.style().unpolish(card)
            card.style().polish(card)
