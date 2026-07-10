from __future__ import annotations

import hashlib
import re
import shutil
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

_INVALID_STEM = re.compile(r'[<>:"/\\|?*\x00]')
_WORKPIECE_SUFFIXES = {".stl", ".pcd"}


def thumbnail_cache_path_for_workpiece(cache_root: Path, workpiece_path: Path) -> Path:
    """Return the cache location keyed by a workpiece's resolved path."""
    path = Path(workpiece_path).resolve()
    digest = hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:16]
    return Path(cache_root) / f"{path.stem}_{digest}.png"


@dataclass(frozen=True)
class StlCatalogEntry:
    path: Path
    name: str
    category: str
    subcategory: str
    size_bytes: int
    modified_ts: float
    kind: str = "stl"  # stl | pcd

    @property
    def size_label(self) -> str:
        size = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024.0 or unit == "GB":
                if unit == "B":
                    return f"{int(size)} B"
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{self.size_bytes} B"

    @property
    def modified_label(self) -> str:
        return datetime.fromtimestamp(self.modified_ts).strftime("%Y-%m-%d %H:%M")

    @property
    def category_label(self) -> str:
        if self.subcategory:
            return f"{self.category} / {self.subcategory}"
        return self.category

    @property
    def format_label(self) -> str:
        return "点云 PCD" if self.kind == "pcd" else "STL"

    def thumb_cache_path(self, cache_root: Path) -> Path:
        return thumbnail_cache_path_for_workpiece(cache_root, self.path)


@dataclass
class StlSubcategoryNode:
    name: str
    count: int = 0


@dataclass
class StlCategoryNode:
    name: str
    count: int = 0
    children: list[StlSubcategoryNode] = field(default_factory=list)


def _path_categories(stl_root: Path, file_path: Path) -> tuple[str, str]:
    rel = file_path.resolve().relative_to(stl_root.resolve())
    parts = rel.parts[:-1]
    if not parts:
        return "未分类", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], "/".join(parts[1:])


def _scan_workpiece_file(stl_root: Path, path: Path) -> StlCatalogEntry:
    stat = path.stat()
    category, subcategory = _path_categories(stl_root, path)
    ext = path.suffix.lower()
    kind = "pcd" if ext == ".pcd" else "stl"
    return StlCatalogEntry(
        path=path.resolve(),
        name=path.stem,
        category=category,
        subcategory=subcategory,
        size_bytes=int(stat.st_size),
        modified_ts=float(stat.st_mtime),
        kind=kind,
    )


def scan_stl_directory(stl_root: Path) -> list[StlCatalogEntry]:
    stl_root = Path(stl_root)
    if not stl_root.is_dir():
        return []
    entries: list[StlCatalogEntry] = []
    seen: set[str] = set()
    for path in sorted(stl_root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in _WORKPIECE_SUFFIXES:
            continue
        key = str(path.resolve()).lower()
        if key in seen:
            continue
        seen.add(key)
        entries.append(_scan_workpiece_file(stl_root, path))
    entries.sort(key=lambda item: item.modified_ts, reverse=True)
    return entries


def validate_workpiece_stem(name: str) -> str | None:
    stem = name.strip().strip(".")
    if not stem:
        return "名称不能为空"
    if _INVALID_STEM.search(stem):
        return "名称含非法字符 < > : \" / \\ | ? *"
    return None


def catalog_import_dir(
    stl_root: Path,
    category: str,
    subcategory: str | None,
) -> Path:
    """按当前分类筛选决定导入目标子目录。"""
    stl_root = Path(stl_root)
    if category and category != "未分类":
        dest = stl_root / category
        if subcategory:
            dest = dest.joinpath(*subcategory.split("/"))
        return dest
    return stl_root


def import_stl_to_catalog(
    source: Path,
    stl_root: Path,
    *,
    category: str,
    subcategory: str | None,
) -> Path:
    source = Path(source)
    suffix = source.suffix.lower()
    if suffix not in _WORKPIECE_SUFFIXES:
        raise ValueError("仅支持导入 .stl / .pcd 文件")
    dest_dir = catalog_import_dir(stl_root, category, subcategory)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stem = source.stem
    err = validate_workpiece_stem(stem)
    if err:
        raise ValueError(err)
    dest = dest_dir / f"{stem}{suffix}"
    counter = 1
    while dest.exists():
        dest = dest_dir / f"{stem}_{counter}{suffix}"
        counter += 1
    shutil.copy2(source, dest)
    return dest.resolve()


def remove_workpiece_entry(entry: StlCatalogEntry, *, thumb_cache_root: Path) -> None:
    from welding_app.io.welds_catalog import welds_json_path_for_workpiece

    path = Path(entry.path)
    if path.is_file():
        path.unlink()
    welds = welds_json_path_for_workpiece(path)
    if welds.is_file():
        welds.unlink()
    thumb = entry.thumb_cache_path(thumb_cache_root)
    if thumb.is_file():
        thumb.unlink()


def rename_workpiece_entry(
    entry: StlCatalogEntry,
    new_stem: str,
    *,
    thumb_cache_root: Path,
) -> Path:
    from welding_app.io.welds_catalog import welds_json_path_for_workpiece

    err = validate_workpiece_stem(new_stem)
    if err:
        raise ValueError(err)
    old_path = Path(entry.path)
    new_path = old_path.with_name(f"{new_stem}{old_path.suffix}")
    if new_path.resolve() == old_path.resolve():
        return old_path.resolve()
    if new_path.exists():
        raise ValueError(f"已存在同名工件：{new_path.name}")
    old_path.rename(new_path)
    welds_old = welds_json_path_for_workpiece(old_path)
    if welds_old.is_file():
        welds_new = welds_json_path_for_workpiece(new_path)
        welds_new.parent.mkdir(parents=True, exist_ok=True)
        welds_old.rename(welds_new)
    thumb_old = entry.thumb_cache_path(thumb_cache_root)
    thumb_new = thumbnail_cache_path_for_workpiece(thumb_cache_root, new_path)
    if thumb_old.is_file():
        thumb_new.parent.mkdir(parents=True, exist_ok=True)
        thumb_old.replace(thumb_new)
    elif thumb_new.is_file():
        # A deleted workpiece may have left a cache entry with this future name.
        # It cannot be trusted for the newly renamed file.
        thumb_new.unlink()
    return new_path.resolve()


def build_category_tree(entries: list[StlCatalogEntry]) -> list[StlCategoryNode]:
    """一级：目录名；二级：子目录路径（相对一级）。"""
    nodes: dict[str, StlCategoryNode] = {}
    for entry in entries:
        cat = entry.category
        if cat not in nodes:
            nodes[cat] = StlCategoryNode(name=cat)
        nodes[cat].count += 1
        if entry.subcategory:
            child_map = {c.name: c for c in nodes[cat].children}
            if entry.subcategory not in child_map:
                nodes[cat].children.append(StlSubcategoryNode(name=entry.subcategory))
                child_map[entry.subcategory] = nodes[cat].children[-1]
            child_map[entry.subcategory].count += 1
    ordered = sorted(nodes.values(), key=lambda n: (-n.count, n.name))
    for node in ordered:
        node.children.sort(key=lambda c: (-c.count, c.name))
    return ordered


def catalog_directory_signature(stl_root: Path) -> tuple[int, float]:
    """轻量目录指纹：文件数 + 最新 mtime，用于判断是否需要重新扫描。"""
    stl_root = Path(stl_root)
    if not stl_root.is_dir():
        return (0, 0.0)
    count = 0
    max_mtime = 0.0
    for path in stl_root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in _WORKPIECE_SUFFIXES:
            continue
        count += 1
        try:
            max_mtime = max(max_mtime, float(path.stat().st_mtime))
        except OSError:
            continue
    return (count, max_mtime)


def is_thumbnail_cache_valid(entry: StlCatalogEntry, cache_root: Path) -> bool:
    cache_path = entry.thumb_cache_path(cache_root)
    if not cache_path.is_file():
        return False
    try:
        return cache_path.stat().st_mtime >= entry.path.stat().st_mtime
    except OSError:
        return False


_thumb_plotter_lock = threading.Lock()
_shared_thumb_plotter = None
_shared_thumb_plotter_size: tuple[int, int] = (0, 0)


def read_stl_mesh_for_display(stl_path: Path) -> object:
    """读取 STL 并三角化，避免 VTK 不支持的多面体单元弹出错误窗口。"""
    from welding_app.vtk_support import silence_vtk_output_window

    silence_vtk_output_window()
    import pyvista as pv

    mesh = pv.read(str(stl_path))
    if mesh.n_points == 0:
        raise ValueError("STL 模型为空")
    try:
        if not mesh.is_all_triangles:
            mesh = mesh.triangulate()
        mesh = mesh.clean()
    except Exception:
        pass
    if mesh.n_cells == 0:
        raise ValueError("STL 模型无有效三角面")
    return mesh


def render_stl_thumbnail(stl_path: Path, output_path: Path, *, width: int = 320, height: int = 220) -> None:
    """离屏渲染 STL 缩略图；复用单个 Plotter（线程内需持锁调用）。"""
    global _shared_thumb_plotter, _shared_thumb_plotter_size
    import pyvista as pv

    mesh = read_stl_mesh_for_display(stl_path)

    size = (int(width), int(height))
    with _thumb_plotter_lock:
        if _shared_thumb_plotter is None or _shared_thumb_plotter_size != size:
            if _shared_thumb_plotter is not None:
                _shared_thumb_plotter.close()
            _shared_thumb_plotter = pv.Plotter(off_screen=True, window_size=size)
            _shared_thumb_plotter_size = size
        else:
            _shared_thumb_plotter.clear()

        plotter = _shared_thumb_plotter
        plotter.set_background("#0b0f14", top="#151b22")
        plotter.add_mesh(
            mesh,
            color="#8fa8bc",
            smooth_shading=True,
            show_edges=False,
            opacity=0.95,
        )
        plotter.view_isometric()
        plotter.camera.zoom(0.9)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        plotter.screenshot(str(output_path), transparent_background=False)
