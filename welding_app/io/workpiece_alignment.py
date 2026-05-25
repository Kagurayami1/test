"""工件 STL 与 PCD/焊缝坐标系对齐（导出 STL 常带 CAD 原点平移）。"""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

from welding_app.io.pcd import read_pcd
from welding_app.io.welds_catalog import load_welds_for_workpiece


def workpiece_stem(path: Path) -> str:
    stem = Path(path).stem
    if stem.endswith(".sampled"):
        stem = stem[: -len(".sampled")]
    return stem


def sibling_pcd_path(workpiece_path: Path) -> Path | None:
    """`减速机支座B(2).stl` → 同目录 `减速机支座B(2).sampled.pcd` / `.pcd`。"""
    parent = Path(workpiece_path).parent
    stem = workpiece_stem(workpiece_path)
    for name in (f"{stem}.sampled.pcd", f"{stem}.pcd"):
        candidate = parent / name
        if candidate.is_file():
            return candidate
    return None


def stl_axis_bounds(stl_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """解析二进制 STL 包围盒（不依赖 PyVista）。"""
    data = Path(stl_path).read_bytes()
    if len(data) < 84:
        raise ValueError("STL 文件过短")
    triangle_count = struct.unpack_from("<I", data, 80)[0]
    if triangle_count <= 0:
        raise ValueError("STL 无三角面")
    mins = np.array([np.inf, np.inf, np.inf], dtype=np.float64)
    maxs = np.array([-np.inf, -np.inf, -np.inf], dtype=np.float64)
    for index in range(triangle_count):
        offset = 84 + index * 50 + 12
        if offset + 36 > len(data):
            break
        v0, v1, v2, v3, v4, v5, v6, v7, v8 = struct.unpack_from("<9f", data, offset)
        for x, y, z in ((v0, v1, v2), (v3, v4, v5), (v6, v7, v8)):
            mins[0] = min(mins[0], x)
            mins[1] = min(mins[1], y)
            mins[2] = min(mins[2], z)
            maxs[0] = max(maxs[0], x)
            maxs[1] = max(maxs[1], y)
            maxs[2] = max(maxs[2], z)
    if not np.all(np.isfinite(mins)):
        raise ValueError("STL 包围盒无效")
    return mins, maxs


def translation_align_min(
    stl_path: Path,
    reference_points: np.ndarray,
) -> np.ndarray:
    """将 STL 最小角点对齐到参考点云/焊缝的最小角点（与实测 CAD/PCD 一致）。"""
    stl_min, _ = stl_axis_bounds(stl_path)
    ref = np.asarray(reference_points, dtype=np.float64)
    if ref.ndim != 2 or ref.shape[1] != 3 or ref.shape[0] == 0:
        raise ValueError("参考点为空")
    ref_min = ref.min(axis=0)
    return ref_min - stl_min


def stl_alignment_offset_mm(stl_path: Path, *, pcd_read_max_points: int = 80_000) -> np.ndarray | None:
    """
    若同主名 PCD 存在则按 PCD 对齐；否则按 welds.json 点列对齐。
    无法计算时返回 None（不做变换）。
    """
    stl_path = Path(stl_path)
    if stl_path.suffix.lower() != ".stl":
        return None

    pcd_path = sibling_pcd_path(stl_path)
    if pcd_path is not None:
        try:
            cloud = read_pcd(pcd_path, max_points=pcd_read_max_points)
            return translation_align_min(stl_path, cloud.points)
        except Exception:
            pass

    welds = load_welds_for_workpiece(stl_path)
    if welds:
        try:
            ref = np.vstack([seam.points for seam in welds])
            return translation_align_min(stl_path, ref)
        except Exception:
            pass
    return None
