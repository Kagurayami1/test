"""Infer weld face normals from STL manifold edges near a seam polyline."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from weld_regen_tool.stl_mesh import ManifoldEdge, StlMesh


def _unit(vector: np.ndarray) -> np.ndarray | None:
    arr = np.asarray(vector, dtype=np.float64).reshape(3)
    norm = float(np.linalg.norm(arr))
    if not np.isfinite(norm) or norm <= 1e-12:
        return None
    return arr / norm


def _canonical_normal(normal: np.ndarray) -> np.ndarray:
    unit = _unit(normal)
    if unit is None:
        return normal
    for component in unit:
        if abs(component) > 1e-9:
            if component < 0:
                return -unit
            break
    return unit


def _normal_pair_key(na: np.ndarray, nb: np.ndarray) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    a = _canonical_normal(na)
    b = _canonical_normal(nb)
    key_a = tuple(round(float(x), 4) for x in a)
    key_b = tuple(round(float(x), 4) for x in b)
    return (key_a, key_b) if key_a <= key_b else (key_b, key_a)


def _point_segment_distance(point: np.ndarray, seg_a: np.ndarray, seg_b: np.ndarray) -> float:
    ab = seg_b - seg_a
    denom = float(np.dot(ab, ab))
    if denom <= 1e-18:
        return float(np.linalg.norm(point - seg_a))
    t = float(np.clip(np.dot(point - seg_a, ab) / denom, 0.0, 1.0))
    closest = seg_a + t * ab
    return float(np.linalg.norm(point - closest))


def _segment_segment_distance(a0: np.ndarray, a1: np.ndarray, b0: np.ndarray, b1: np.ndarray) -> float:
    samples = np.linspace(0.0, 1.0, 9)
    dists = [
        _point_segment_distance(a0 + t * (a1 - a0), b0, b1)
        for t in samples
    ]
    dists.extend(
        _point_segment_distance(b0 + t * (b1 - b0), a0, a1)
        for t in samples
    )
    return float(min(dists))


def _direction_alignment(a: np.ndarray, b: np.ndarray) -> float:
    ua = _unit(a)
    ub = _unit(b)
    if ua is None or ub is None:
        return 0.0
    return abs(float(np.dot(ua, ub)))


@dataclass(frozen=True)
class FaceInferenceResult:
    face_normal_a: np.ndarray | None
    face_normal_b: np.ndarray | None
    bisector_normal_45deg: np.ndarray | None
    weld_plane_normal: np.ndarray | None
    match_count: int
    reason: str = ""


def infer_face_normals_for_polyline(
    mesh: StlMesh,
    polyline_mm: np.ndarray,
    *,
    distance_tol_mm: float = 2.0,
    direction_min_alignment: float = 0.85,
    sample_step_mm: float = 2.0,
) -> FaceInferenceResult:
    pts = np.asarray(polyline_mm, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[0] < 2 or pts.shape[1] != 3:
        return FaceInferenceResult(None, None, None, None, 0, reason="invalid_polyline")

    tangent = _unit(pts[-1] - pts[0])
    if tangent is None:
        return FaceInferenceResult(None, None, None, None, 0, reason="degenerate_polyline")

    votes: dict[tuple[tuple[float, float, float], tuple[float, float, float]], float] = defaultdict(float)
    match_count = 0

    for edge in mesh.manifold_edges:
        edge_dir = edge.direction
        if edge_dir is None:
            continue
        if _direction_alignment(edge_dir, tangent) < direction_min_alignment:
            continue
        dist = _segment_segment_distance(pts[0], pts[-1], edge.v0, edge.v1)
        if dist > distance_tol_mm:
            continue

        na = _unit(edge.normal_a)
        nb = _unit(edge.normal_b)
        if na is None or nb is None:
            continue
        if abs(float(np.dot(na, nb))) > 0.98:
            continue
        if abs(float(np.dot(na, tangent))) > 0.35 or abs(float(np.dot(nb, tangent))) > 0.35:
            continue

        edge_len = float(np.linalg.norm(edge.v1 - edge.v0))
        votes[_normal_pair_key(na, nb)] += max(edge_len, sample_step_mm)
        match_count += 1

    if not votes:
        return FaceInferenceResult(None, None, None, None, 0, reason="no_matching_mesh_edge")

    best_key = max(votes, key=votes.get)
    na = np.array(best_key[0], dtype=np.float64)
    nb = np.array(best_key[1], dtype=np.float64)

    bisector = _unit(na + nb)
    if bisector is None:
        return FaceInferenceResult(None, None, None, None, match_count, reason="degenerate_bisector")

    plane = _unit(np.cross(tangent, bisector))
    if plane is None:
        plane = _unit(np.cross(tangent, na))
    if plane is None:
        return FaceInferenceResult(na, nb, bisector, None, match_count, reason="missing_plane_normal")

    return FaceInferenceResult(na, nb, bisector, plane, match_count, reason="ok")


def orient_normals_consistent(
    na: np.ndarray,
    nb: np.ndarray,
    bisector: np.ndarray,
    midpoint: np.ndarray,
    mesh: StlMesh,
) -> tuple[np.ndarray, np.ndarray]:
    """Flip normals so they point away from the local mesh interior (outward heuristic)."""
    center = 0.5 * (mesh.bounds[0] + mesh.bounds[1])
    outward = _unit(midpoint - center)
    if outward is None:
        return na, nb

    na_u = _unit(na)
    nb_u = _unit(nb)
    if na_u is None or nb_u is None:
        return na, nb

    if float(np.dot(na_u, outward)) < 0.0:
        na_u = -na_u
    if float(np.dot(nb_u, outward)) < 0.0:
        nb_u = -nb_u
    return na_u, nb_u
