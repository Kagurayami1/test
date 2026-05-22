from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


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
        digest = hashlib.sha1(str(self.path.resolve()).encode("utf-8")).hexdigest()[:16]
        return cache_root / f"{self.name}_{digest}.png"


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


def _scan_glob(stl_root: Path, pattern: str, *, kind: str) -> list[StlCatalogEntry]:
    entries: list[StlCatalogEntry] = []
    for path in sorted(stl_root.rglob(pattern)):
        if not path.is_file():
            continue
        stat = path.stat()
        category, subcategory = _path_categories(stl_root, path)
        entries.append(
            StlCatalogEntry(
                path=path.resolve(),
                name=path.stem,
                category=category,
                subcategory=subcategory,
                size_bytes=int(stat.st_size),
                modified_ts=float(stat.st_mtime),
                kind=kind,
            )
        )
    return entries


def scan_stl_directory(stl_root: Path) -> list[StlCatalogEntry]:
    stl_root = Path(stl_root)
    if not stl_root.is_dir():
        return []
    entries: list[StlCatalogEntry] = []
    entries.extend(_scan_glob(stl_root, "*.stl", kind="stl"))
    entries.extend(_scan_glob(stl_root, "*.pcd", kind="pcd"))
    entries.sort(key=lambda item: item.modified_ts, reverse=True)
    return entries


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
    for pattern in ("*.stl", "*.pcd"):
        for path in stl_root.rglob(pattern):
            if not path.is_file():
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
