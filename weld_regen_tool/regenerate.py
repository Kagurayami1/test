"""Regenerate weld sidecar JSON from STL mesh edge adjacency."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from welding_app.io.workpiece_alignment import stl_alignment_offset_mm, translation_align_min

from weld_regen_tool.infer_faces import FaceInferenceResult, infer_face_normals_for_polyline, orient_normals_consistent
from weld_regen_tool.stl_mesh import StlMesh


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _vec3_list(vector: np.ndarray | None) -> list[float]:
    if vector is None:
        return []
    return [float(x) for x in np.asarray(vector, dtype=np.float64).reshape(3)]


def _unit(vector: np.ndarray) -> np.ndarray | None:
    arr = np.asarray(vector, dtype=np.float64).reshape(3)
    norm = float(np.linalg.norm(arr))
    if not np.isfinite(norm) or norm <= 1e-12:
        return None
    return arr / norm


def _polyline_length_mm(points: np.ndarray) -> float:
    pts = np.asarray(points, dtype=np.float64)
    if pts.shape[0] < 2:
        return 0.0
    return float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1)))


def _direction_vector(points: np.ndarray) -> list[float]:
    tangent = _unit(points[-1] - points[0])
    if tangent is None:
        return [0.0, 0.0, 0.0]
    return [float(x) for x in tangent]


@dataclass(frozen=True)
class WeldRegenSummary:
    weld_id: str
    status: str
    match_count: int
    reason: str
    had_invalid_bisector: bool


def regenerate_weld_record(
    weld: dict[str, Any],
    mesh: StlMesh,
    *,
    distance_tol_mm: float = 2.0,
) -> tuple[dict[str, Any], WeldRegenSummary]:
    weld_id = str(weld.get("weld_id", "")).strip()
    pts_raw = weld.get("polyline_points_cad")
    if not isinstance(pts_raw, list) or len(pts_raw) < 2:
        return weld, WeldRegenSummary(weld_id, "skipped", 0, "missing_polyline", False)

    points = np.asarray(pts_raw, dtype=np.float64)
    old_warnings = list((weld.get("meta") or {}).get("warnings") or [])
    had_invalid = "bisector_normal_invalid" in old_warnings

    inference = infer_face_normals_for_polyline(mesh, points, distance_tol_mm=distance_tol_mm)
    if inference.face_normal_a is not None and inference.face_normal_b is not None:
        midpoint = 0.5 * (points[0] + points[-1])
        bisector_ref = (
            inference.bisector_normal_45deg
            if inference.bisector_normal_45deg is not None
            else inference.face_normal_a
        )
        na, nb = orient_normals_consistent(
            inference.face_normal_a,
            inference.face_normal_b,
            bisector_ref,
            midpoint,
            mesh,
        )
        bisector = _unit(na + nb)
        tangent = _unit(points[-1] - points[0])
        plane = _unit(np.cross(tangent, bisector)) if tangent is not None and bisector is not None else inference.weld_plane_normal
        inference = FaceInferenceResult(na, nb, bisector, plane, inference.match_count, inference.reason)

    out = dict(weld)
    out["start_point_cad_mm"] = [float(x) for x in points[0]]
    out["end_point_cad_mm"] = [float(x) for x in points[-1]]
    out["length_mm"] = round(_polyline_length_mm(points), 3)
    out["direction_vector"] = _direction_vector(points)
    out["face_normal_a"] = _vec3_list(inference.face_normal_a)
    out["face_normal_b"] = _vec3_list(inference.face_normal_b)
    out["bisector_normal_45deg"] = _vec3_list(inference.bisector_normal_45deg)
    out["weld_plane_normal"] = _vec3_list(inference.weld_plane_normal)

    meta = dict(weld.get("meta") or {})
    warnings = [w for w in old_warnings if w != "bisector_normal_invalid"]
    if inference.bisector_normal_45deg is None:
        warnings.append("bisector_normal_invalid")
        status = "needs_review"
        confidence = 0.0
    else:
        status = "accepted"
        confidence = min(1.0, 0.5 + 0.1 * inference.match_count)

    meta["algorithm_version"] = "weld_regen_tool_v1"
    meta["regenerated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    meta["regen_match_count"] = inference.match_count
    meta["regen_reason"] = inference.reason
    meta["warnings"] = warnings
    out["meta"] = meta
    out["status"] = status
    out["confidence"] = round(confidence, 3)
    out["source"] = "regenerated"

    return out, WeldRegenSummary(
        weld_id=weld_id,
        status=status,
        match_count=inference.match_count,
        reason=inference.reason,
        had_invalid_bisector=had_invalid,
    )


def _alignment_offset_mm(stl_path: Path, welds_in: list[dict[str, Any]]) -> np.ndarray:
    offset = stl_alignment_offset_mm(stl_path)
    if offset is not None:
        return np.asarray(offset, dtype=np.float64)
    ref_points: list[list[float]] = []
    for item in welds_in:
        pts = item.get("polyline_points_cad")
        if isinstance(pts, list):
            ref_points.extend(pts)
    if not ref_points:
        return np.zeros(3, dtype=np.float64)
    return translation_align_min(stl_path, np.asarray(ref_points, dtype=np.float64))


def regenerate_welds_document(
    stl_path: Path,
    welds_path: Path,
    *,
    distance_tol_mm: float = 2.0,
) -> tuple[dict[str, Any], list[WeldRegenSummary]]:
    raw = json.loads(welds_path.read_text(encoding="utf-8"))
    welds_in = raw.get("welds")
    if not isinstance(welds_in, list):
        raise ValueError("welds.json 缺少 welds 数组")

    alignment_offset = _alignment_offset_mm(stl_path, welds_in)
    mesh = StlMesh.from_path(stl_path, translation_mm=alignment_offset)

    summaries: list[WeldRegenSummary] = []
    welds_out: list[dict[str, Any]] = []
    for item in welds_in:
        if not isinstance(item, dict):
            continue
        regenerated, summary = regenerate_weld_record(item, mesh, distance_tol_mm=distance_tol_mm)
        welds_out.append(regenerated)
        summaries.append(summary)

    document = {
        "schema_version": raw.get("schema_version", "1.0.0"),
        "model_id": raw.get("model_id", stl_path.stem),
        "model_hash": _sha256_file(stl_path),
        "unit": raw.get("unit", "mm"),
        "frame": raw.get("frame", "cad_assembly"),
        "source_stl": stl_path.name,
        "source_welds": welds_path.name,
        "regenerated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "stl_alignment_offset_mm": [float(x) for x in alignment_offset],
        "welds": welds_out,
    }
    return document, summaries


def write_regenerated_outputs(
    stl_path: Path,
    welds_path: Path,
    output_dir: Path,
    *,
    distance_tol_mm: float = 2.0,
    copy_stl: bool = True,
) -> tuple[Path, Path, list[WeldRegenSummary]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    document, summaries = regenerate_welds_document(
        stl_path,
        welds_path,
        distance_tol_mm=distance_tol_mm,
    )
    alignment_offset = np.asarray(document.get("stl_alignment_offset_mm", [0, 0, 0]), dtype=np.float64)
    mesh = StlMesh.from_path(stl_path, translation_mm=alignment_offset)

    out_welds = output_dir / welds_path.name
    out_report = output_dir / f"{welds_path.stem}.regen_report.json"
    out_welds.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = {
        "stl": str(stl_path.resolve()),
        "input_welds": str(welds_path.resolve()),
        "output_welds": str(out_welds.resolve()),
        "distance_tol_mm": distance_tol_mm,
        "stl_alignment_offset_mm": [float(x) for x in alignment_offset],
        "manifold_edge_count": len(mesh.manifold_edges),
        "summary": {
            "total": len(summaries),
            "accepted": sum(1 for s in summaries if s.status == "accepted"),
            "needs_review": sum(1 for s in summaries if s.status == "needs_review"),
            "fixed_from_invalid": sum(
                1 for s in summaries if s.had_invalid_bisector and s.status == "accepted"
            ),
        },
        "welds": [
            {
                "weld_id": s.weld_id,
                "status": s.status,
                "match_count": s.match_count,
                "reason": s.reason,
                "had_invalid_bisector": s.had_invalid_bisector,
            }
            for s in summaries
        ],
    }
    out_report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if copy_stl:
        import shutil

        shutil.copy2(stl_path, output_dir / stl_path.name)

    return out_welds, out_report, summaries
