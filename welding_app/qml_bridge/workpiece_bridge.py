from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QObject, QRunnable, QThreadPool, QUrl, Signal, Slot

from welding_app.config import WORKPIECE_STL_DIR, WORKPIECE_STL_THUMB_CACHE
from welding_app.io.stl_catalog import (
    StlCatalogEntry,
    build_category_tree,
    import_stl_to_catalog,
    is_thumbnail_cache_valid,
    render_stl_thumbnail,
    remove_workpiece_entry,
    rename_workpiece_entry,
    scan_stl_directory,
    thumbnail_cache_path_for_workpiece,
    validate_workpiece_stem,
)
from welding_app.io.welds_catalog import load_welds_for_workpiece, welds_json_path_for_workpiece
from welding_app.qml_bridge._list_model import DictListModel


class _ThumbnailSignals(QObject):
    finished = Signal(str, str, int)
    failed = Signal(str, int)


class _ThumbnailRunnable(QRunnable):
    def __init__(
        self,
        signals: _ThumbnailSignals,
        *,
        entry: StlCatalogEntry,
        cache_root: Path,
        epoch: int,
    ) -> None:
        super().__init__()
        self._signals = signals
        self._entry = entry
        self._cache_root = Path(cache_root)
        self._epoch = int(epoch)
        self.setAutoDelete(True)

    def run(self) -> None:
        try:
            cache_path = self._entry.thumb_cache_path(self._cache_root)
            if not is_thumbnail_cache_valid(self._entry, self._cache_root):
                render_stl_thumbnail(self._entry.path, cache_path)
            self._signals.finished.emit(str(self._entry.path), str(cache_path), self._epoch)
        except Exception:
            self._signals.failed.emit(str(self._entry.path), self._epoch)


class WorkpieceBridge(QObject):
    """Workpiece catalog data and safe file actions for the QML page."""

    selectionChanged = Signal()
    selectedThumbnailChanged = Signal()
    catalogChanged = Signal()
    filterChanged = Signal()
    actionRequested = Signal(str, object)
    operationFailed = Signal(str)

    def __init__(
        self,
        workpiece_root: Path = WORKPIECE_STL_DIR,
        *,
        thumbnail_cache_root: Path = WORKPIECE_STL_THUMB_CACHE,
    ) -> None:
        super().__init__()
        self._root = Path(workpiece_root)
        self._thumbnail_cache_root = Path(thumbnail_cache_root)
        self._entries: list[StlCatalogEntry] = []
        self._visible_entries: list[StlCatalogEntry] = []
        self._selected_path: Path | None = None
        self._thumbnail_sources: dict[Path, str] = {}
        self._thumbnail_failures: set[Path] = set()
        self._thumbnail_pending: set[Path] = set()
        self._thumbnail_epoch = 0
        self._thread_pool = QThreadPool.globalInstance()
        self._thumbnail_signals = _ThumbnailSignals()
        self._thumbnail_signals.finished.connect(self._handle_thumbnail_ready)
        self._thumbnail_signals.failed.connect(self._handle_thumbnail_failed)
        self._search_query = ""
        self._category_name = ""
        self._category_parent = ""
        self.categoryModel = DictListModel(("name", "count", "level", "parent", "selected"), [])
        self.workpieceModel = DictListModel(
            (
                "name",
                "path",
                "formatLabel",
                "categoryLabel",
                "sizeLabel",
                "modifiedLabel",
                "meta",
                "kind",
                "selected",
                "hasWeldSidecar",
                "weldSidecarName",
                "weldCount",
                "thumbnailSource",
                "thumbnailState",
            ),
            [],
        )
        self.refreshCatalog()

    @Property(str, notify=selectionChanged)
    def selectedName(self) -> str:
        entry = self._selected_entry()
        return entry.name if entry is not None else ""

    @Property(str, notify=selectionChanged)
    def selectedPath(self) -> str:
        entry = self._selected_entry()
        return str(entry.path) if entry is not None else ""

    @Property(str, notify=selectionChanged)
    def selectedFormat(self) -> str:
        entry = self._selected_entry()
        if entry is None:
            return ""
        return f"{entry.format_label} - {entry.category_label} - {entry.size_label}"

    @Property(str, notify=selectionChanged)
    def selectedModifiedTime(self) -> str:
        entry = self._selected_entry()
        return entry.modified_label if entry is not None else ""

    @Property(str, notify=selectionChanged)
    def selectedWeldSidecarName(self) -> str:
        entry = self._selected_entry()
        if entry is None:
            return ""
        sidecar = welds_json_path_for_workpiece(entry.path)
        return sidecar.name if sidecar.is_file() else "未发现关联焊缝文件"

    @Property(int, notify=selectionChanged)
    def selectedWeldCount(self) -> int:
        entry = self._selected_entry()
        if entry is None:
            return 0
        seams = load_welds_for_workpiece(entry.path)
        return len(seams or [])

    @Property(str, notify=selectedThumbnailChanged)
    def selectedThumbnailSource(self) -> str:
        entry = self._selected_entry()
        if entry is None:
            return ""
        return self._thumbnail_source_for_entry(entry)

    @Property(str, notify=selectionChanged)
    def selectedKind(self) -> str:
        entry = self._selected_entry()
        return entry.kind.upper() if entry is not None else ""

    @Property(int, notify=selectionChanged)
    def selectedVisibleIndex(self) -> int:
        if self._selected_path is None:
            return -1
        for index, entry in enumerate(self._visible_entries):
            if entry.path == self._selected_path:
                return index
        return -1

    @Property(str, notify=filterChanged)
    def currentCategoryTitle(self) -> str:
        if not self._category_name:
            return "工件列表"
        if self._category_parent:
            return f"{self._category_parent} / {self._category_name}"
        return self._category_name

    @Property(str, notify=filterChanged)
    def searchQuery(self) -> str:
        return self._search_query

    @Property(int, notify=catalogChanged)
    def visibleCount(self) -> int:
        return len(self._visible_entries)

    @Property(int, notify=catalogChanged)
    def totalCount(self) -> int:
        return len(self._entries)

    @Slot()
    def refreshCatalog(self) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        self._thumbnail_cache_root.mkdir(parents=True, exist_ok=True)
        self._thumbnail_epoch += 1
        self._thumbnail_pending.clear()
        self._thumbnail_failures.clear()
        self._entries = scan_stl_directory(self._root)
        if self._selected_path is None and self._entries:
            self._selected_path = self._entries[0].path
        if self._selected_path is not None and not any(e.path == self._selected_path for e in self._entries):
            self._selected_path = self._entries[0].path if self._entries else None
        self._apply_filters()

    @Slot(int)
    def selectWorkpiece(self, row: int) -> None:
        if not 0 <= row < len(self._visible_entries):
            return
        previous_path = self._selected_path
        selected_path = self._visible_entries[row].path
        self._selected_path = selected_path
        if previous_path != selected_path:
            for index, entry in enumerate(self._visible_entries):
                if entry.path == previous_path:
                    self.workpieceModel.update_row(index, {"selected": False})
                elif entry.path == selected_path:
                    self.workpieceModel.update_row(index, {"selected": True})
        self.selectionChanged.emit()

    @Slot(str)
    def selectWorkpieceByPath(self, path: str) -> None:
        candidate = Path(path)
        for entry in self._entries:
            if entry.path == candidate:
                self._selected_path = entry.path
                self._apply_filters(keep_selection=True)
                return

    @Slot(str, str, int)
    def setCategoryFilter(self, name: str, parent: str = "", level: int = -1) -> None:
        if level < 0:
            self._category_name = ""
            self._category_parent = ""
        else:
            self._category_name = name
            self._category_parent = parent
        self._apply_filters()
        self.filterChanged.emit()

    @Slot(str)
    def setSearchQuery(self, query: str) -> None:
        normalized = query.strip()
        if normalized == self._search_query:
            return
        self._search_query = normalized
        self._apply_filters()
        self.filterChanged.emit()

    @Slot(str, result=bool)
    def renameSelected(self, new_name: str) -> bool:
        entry = self._selected_entry()
        if entry is None:
            return False
        err = validate_workpiece_stem(new_name)
        if err:
            self.operationFailed.emit(err)
            return False
        try:
            old_path = entry.path.resolve()
            new_path = rename_workpiece_entry(
                entry,
                new_name.strip(),
                thumb_cache_root=self._thumbnail_cache_root,
            )
            self._selected_path = new_path
            self._migrate_thumbnail_state(old_path, new_path)
        except Exception as exc:
            self.operationFailed.emit(str(exc))
            return False
        self.refreshCatalog()
        return True

    @Slot(result=bool)
    def deleteSelected(self) -> bool:
        entry = self._selected_entry()
        if entry is None:
            return False
        try:
            path = entry.path.resolve()
            remove_workpiece_entry(entry, thumb_cache_root=self._thumbnail_cache_root)
            self._thumbnail_sources.pop(path, None)
            self._thumbnail_failures.discard(path)
            self._thumbnail_pending.discard(path)
        except Exception as exc:
            self.operationFailed.emit(str(exc))
            return False
        self._selected_path = None
        self.refreshCatalog()
        return True

    @Slot(str, result=bool)
    def importWorkpiece(self, source_path: str) -> bool:
        url = QUrl(source_path)
        source = Path(url.toLocalFile()) if url.isLocalFile() else Path(source_path)
        if not source.is_file():
            self.operationFailed.emit("导入文件不存在")
            return False
        category = self._category_parent or self._category_name or "未分类"
        subcategory = self._category_name if self._category_parent else None
        try:
            self._selected_path = import_stl_to_catalog(
                source,
                self._root,
                category=category,
                subcategory=subcategory,
            )
        except Exception as exc:
            self.operationFailed.emit(str(exc))
            return False
        self.refreshCatalog()
        return True

    @Slot(result=bool)
    def importWorkpieceFromDialog(self) -> bool:
        try:
            from PySide6.QtWidgets import QFileDialog

            source_path, _ = QFileDialog.getOpenFileName(
                None,
                "导入工件",
                str(Path.home()),
                "工件文件 (*.stl *.pcd);;STL 模型 (*.stl);;PCD 点云 (*.pcd)",
            )
        except Exception as exc:
            self.operationFailed.emit(str(exc))
            return False
        if not source_path:
            return False
        return self.importWorkpiece(source_path)

    @Slot(str)
    def requestAction(self, action: str) -> None:
        payload = {}
        entry = self._selected_entry()
        if entry is not None:
            payload = {"path": str(entry.path), "name": entry.name}
        self.actionRequested.emit(action, payload)

    @Slot(int)
    def requestThumbnail(self, row: int) -> None:
        if not 0 <= row < len(self._visible_entries):
            return
        self._request_thumbnail_for_entry(self._visible_entries[row])

    @Slot()
    def requestSelectedThumbnail(self) -> None:
        entry = self._selected_entry()
        if entry is not None:
            self._request_thumbnail_for_entry(entry)

    def _selected_entry(self) -> StlCatalogEntry | None:
        if self._selected_path is None:
            return None
        return next((entry for entry in self._entries if entry.path == self._selected_path), None)

    def _apply_filters(self, *, keep_selection: bool = False) -> None:
        query = self._search_query.lower()
        visible: list[StlCatalogEntry] = []
        for entry in self._entries:
            if self._category_name:
                if self._category_parent:
                    if entry.category != self._category_parent or entry.subcategory != self._category_name:
                        continue
                elif entry.category != self._category_name:
                    continue
            if query and not (
                query in entry.name.lower()
                or query in entry.path.name.lower()
                or query in entry.category.lower()
                or query in entry.subcategory.lower()
            ):
                continue
            visible.append(entry)

        self._visible_entries = visible
        if not keep_selection and visible and not any(e.path == self._selected_path for e in visible):
            self._selected_path = visible[0].path
        if not visible and not keep_selection:
            self._selected_path = None
        self.categoryModel.replace_rows(self._category_rows())
        self.workpieceModel.replace_rows(self._workpiece_rows())
        self.catalogChanged.emit()
        self.selectionChanged.emit()

    def _category_rows(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = [
            {
                "name": "全部工件",
                "count": len(self._entries),
                "level": -1,
                "parent": "",
                "selected": not self._category_name,
            }
        ]
        for category in build_category_tree(self._entries):
            rows.append(
                {
                    "name": category.name,
                    "count": category.count,
                    "level": 0,
                    "parent": "",
                    "selected": self._category_name == category.name and not self._category_parent,
                }
            )
            for child in category.children:
                rows.append(
                    {
                        "name": child.name,
                        "count": child.count,
                        "level": 1,
                        "parent": category.name,
                        "selected": self._category_name == child.name and self._category_parent == category.name,
                    }
                )
        return rows

    def _workpiece_rows(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for entry in self._visible_entries:
            sidecar = welds_json_path_for_workpiece(entry.path)
            seams = load_welds_for_workpiece(entry.path)
            thumb_source = self._thumbnail_source_for_entry(entry)
            rows.append(
                {
                    "name": entry.name,
                    "path": str(entry.path),
                    "formatLabel": entry.format_label,
                    "categoryLabel": entry.category_label,
                    "sizeLabel": entry.size_label,
                    "modifiedLabel": entry.modified_label,
                    "meta": f"{entry.format_label} - {entry.category_label} - {entry.size_label}",
                    "kind": entry.kind.upper(),
                    "selected": entry.path == self._selected_path,
                    "hasWeldSidecar": sidecar.is_file(),
                    "weldSidecarName": sidecar.name if sidecar.is_file() else "",
                    "weldCount": len(seams or []),
                    "thumbnailSource": thumb_source,
                    "thumbnailState": self._thumbnail_state_for_entry(entry, thumb_source),
                }
            )
        return rows

    def _thumbnail_source_for_entry(self, entry: StlCatalogEntry) -> str:
        if entry.kind != "stl":
            return ""
        path = entry.path.resolve()
        source = self._thumbnail_sources.get(path)
        if source:
            return source
        try:
            if is_thumbnail_cache_valid(entry, self._thumbnail_cache_root):
                source = QUrl.fromLocalFile(str(entry.thumb_cache_path(self._thumbnail_cache_root))).toString()
                self._thumbnail_sources[path] = source
                return source
        except OSError:
            return ""
        return ""

    def _thumbnail_state_for_entry(self, entry: StlCatalogEntry, source: str) -> str:
        path = entry.path.resolve()
        if entry.kind != "stl":
            return "unsupported"
        if source:
            return "ready"
        if path in self._thumbnail_failures:
            return "failed"
        if path in self._thumbnail_pending:
            return "loading"
        return "idle"

    def _migrate_thumbnail_state(self, old_path: Path, new_path: Path) -> None:
        """Re-key in-memory thumbnail state after a file rename."""
        old_path = Path(old_path).resolve()
        new_path = Path(new_path).resolve()
        if old_path == new_path:
            return

        self._thumbnail_sources.pop(old_path, None)
        self._thumbnail_failures.discard(old_path)
        self._thumbnail_pending.discard(old_path)
        new_thumbnail = thumbnail_cache_path_for_workpiece(self._thumbnail_cache_root, new_path)
        if new_thumbnail.is_file():
            self._thumbnail_sources[new_path] = QUrl.fromLocalFile(str(new_thumbnail)).toString()
        else:
            self._thumbnail_sources.pop(new_path, None)

    def _request_thumbnail_for_entry(self, entry: StlCatalogEntry) -> None:
        if entry.kind != "stl":
            return
        path = entry.path.resolve()
        source = self._thumbnail_source_for_entry(entry)
        if source:
            self._update_thumbnail_row(path, source, "ready")
            return
        if path in self._thumbnail_pending:
            return
        self._thumbnail_pending.add(path)
        self._thumbnail_failures.discard(path)
        self._update_thumbnail_row(path, "", "loading")
        self._thread_pool.start(
            _ThumbnailRunnable(
                self._thumbnail_signals,
                entry=entry,
                cache_root=self._thumbnail_cache_root,
                epoch=self._thumbnail_epoch,
            )
        )

    @Slot(str, str, int)
    def _handle_thumbnail_ready(self, path_text: str, cache_text: str, epoch: int) -> None:
        if epoch != self._thumbnail_epoch:
            return
        path = Path(path_text).resolve()
        self._thumbnail_pending.discard(path)
        source = QUrl.fromLocalFile(cache_text).toString()
        self._thumbnail_sources[path] = source
        self._update_thumbnail_row(path, source, "ready")

    @Slot(str, int)
    def _handle_thumbnail_failed(self, path_text: str, epoch: int) -> None:
        if epoch != self._thumbnail_epoch:
            return
        path = Path(path_text).resolve()
        self._thumbnail_pending.discard(path)
        self._thumbnail_failures.add(path)
        self._update_thumbnail_row(path, "", "failed")

    def _update_thumbnail_row(self, path: Path, source: str, state: str) -> None:
        for index, entry in enumerate(self._visible_entries):
            if entry.path.resolve() == path:
                self.workpieceModel.update_row(
                    index,
                    {
                        "thumbnailSource": source,
                        "thumbnailState": state,
                    },
                )
                break
        if self._selected_path is not None and self._selected_path.resolve() == path:
            self.selectedThumbnailChanged.emit()
