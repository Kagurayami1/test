"""后台生成工件 STL 缩略图，避免阻塞工件管理页 UI。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal

from welding_app.config import WORKPIECE_STL_THUMB_CACHE
from welding_app.io.stl_catalog import StlCatalogEntry, is_thumbnail_cache_valid, render_stl_thumbnail


class StlThumbnailSignals(QObject):
    finished = Signal(str, str, int)  # stl_path, cache_path, epoch
    failed = Signal(str, int)  # stl_path, epoch


class StlThumbnailRunnable(QRunnable):
    def __init__(
        self,
        signals: StlThumbnailSignals,
        *,
        entry: StlCatalogEntry,
        epoch: int,
        cache_root: Path = WORKPIECE_STL_THUMB_CACHE,
    ) -> None:
        super().__init__()
        self._signals = signals
        self._entry = entry
        self._epoch = int(epoch)
        self._cache_root = Path(cache_root)
        self.setAutoDelete(True)

    def run(self) -> None:
        path_key = str(self._entry.path)
        cache_path = self._entry.thumb_cache_path(self._cache_root)
        try:
            if not is_thumbnail_cache_valid(self._entry, self._cache_root):
                render_stl_thumbnail(self._entry.path, cache_path)
            self._signals.finished.emit(path_key, str(cache_path), self._epoch)
        except Exception:
            self._signals.failed.emit(path_key, self._epoch)
