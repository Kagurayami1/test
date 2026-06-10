"""工件焊缝 sidecar：与工件同目录的 *.welds.json（通常放在 resources/stl）。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class WeldSeamDef:
    weld_id: str
    label: str
    points: np.ndarray  # N×3，与 JSON unit 一致（本项目 PCD 为 mm，保持 mm）
    unit: str = "mm"
    face_normal_a: np.ndarray | None = None
    face_normal_b: np.ndarray | None = None
    bisector_normal_45deg: np.ndarray | None = None


def welds_json_path_for_workpiece(workpiece_path: Path) -> Path:
    """`减速机支座B(2).sampled.pcd` → `减速机支座B(2).welds.json`。"""
    stem = Path(workpiece_path).stem
    if stem.endswith(".sampled"):
        stem = stem[: -len(".sampled")]
    return Path(workpiece_path).with_name(f"{stem}.welds.json")


def load_welds_for_workpiece(workpiece_path: Path) -> list[WeldSeamDef] | None:
    path = welds_json_path_for_workpiece(workpiece_path)
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    items = raw.get("welds")
    if not isinstance(items, list) or not items:
        return None

    unit = str(raw.get("unit", "mm")).lower()
    # 与 sampled PCD 对齐：点云为 CAD 毫米坐标，焊缝勿换算成米
    scale = 1.0

    seams: list[WeldSeamDef] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        weld_id = str(item.get("weld_id", "")).strip()
        if not weld_id:
            continue
        pts_raw = item.get("polyline_points_cad")
        if not isinstance(pts_raw, list) or len(pts_raw) < 2:
            continue
        try:
            pts = np.asarray(pts_raw, dtype=np.float64) * scale
        except (TypeError, ValueError):
            continue
        if pts.ndim != 2 or pts.shape[1] != 3:
            continue
        status = str(item.get("status", "")).strip()
        label = weld_id
        if status:
            label = f"{weld_id} ({status})"
        seams.append(
            WeldSeamDef(
                weld_id=weld_id,
                label=label,
                points=pts,
                unit=unit,
                face_normal_a=_parse_vector3(item.get("face_normal_a")),
                face_normal_b=_parse_vector3(item.get("face_normal_b")),
                bisector_normal_45deg=_parse_vector3(item.get("bisector_normal_45deg")),
            )
        )
    return seams or None


def _parse_vector3(value: object) -> np.ndarray | None:
    if not isinstance(value, list) or len(value) != 3:
        return None
    try:
        arr = np.asarray(value, dtype=np.float64).reshape(3)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(arr).all() or float(np.linalg.norm(arr)) <= 1e-12:
        return None
    return arr


def polyline_length(points: np.ndarray) -> float:
    pts = np.asarray(points, dtype=np.float64)
    if pts.shape[0] < 2:
        return 0.0
    return float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1)))


def format_polyline_length(points: np.ndarray, *, unit: str = "mm") -> str:
    length = polyline_length(points)
    u = unit.lower()
    if u in ("mm", "millimeter", "millimetre"):
        if length >= 1000.0:
            return f"{length / 1000.0:.3f} m"
        return f"{length:.1f} mm"
    if length >= 1.0:
        return f"{length:.3f} m"
    if length >= 0.01:
        return f"{length * 100:.2f} cm"
    return f"{length * 1000:.1f} mm"
