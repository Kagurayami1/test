from __future__ import annotations

from pathlib import Path

import numpy as np
import open3d as o3d
import pyvista as pv


def load_stl_mesh(path: Path) -> o3d.geometry.TriangleMesh:
    try:
        mesh = o3d.io.read_triangle_mesh(str(path))
    except UnicodeDecodeError:
        mesh = _load_stl_mesh_with_pyvista(path)
    if mesh.is_empty() or len(mesh.triangles) == 0:
        raise ValueError(f"STL mesh is empty or unsupported: {path}")
    mesh.compute_vertex_normals()
    mesh.compute_triangle_normals()
    return mesh


def sample_stl_surface_points(path: Path, point_count: int = 80_000) -> np.ndarray:
    if point_count <= 0:
        raise ValueError("point_count must be positive.")
    mesh = load_stl_mesh(path)
    sampled = mesh.sample_points_uniformly(number_of_points=int(point_count))
    points = np.asarray(sampled.points, dtype=float)
    if points.shape[0] == 0:
        raise ValueError(f"STL sampling produced no points: {path}")
    return points


def sample_stl_top_visible_points(
    path: Path,
    point_count: int = 80_000,
    *,
    min_normal_z: float = 0.2,
) -> np.ndarray:
    """Sample STL points biased toward CAD +Z faces (visible in top-down capture)."""
    if point_count <= 0:
        raise ValueError("point_count must be positive.")
    mesh = load_stl_mesh(path)
    points = _sample_weighted_triangles(
        mesh,
        point_count=int(point_count),
        weights=_triangle_top_visibility_weights(mesh, min_normal_z=min_normal_z),
    )
    if points.shape[0] == 0:
        return sample_stl_surface_points(path, point_count=point_count)
    return points


def _triangle_top_visibility_weights(mesh: o3d.geometry.TriangleMesh, *, min_normal_z: float) -> np.ndarray:
    triangles = np.asarray(mesh.triangles, dtype=int)
    vertices = np.asarray(mesh.vertices, dtype=float)
    normals = np.asarray(mesh.triangle_normals, dtype=float)
    if triangles.shape[0] == 0:
        return np.zeros(0, dtype=float)

    v0 = vertices[triangles[:, 0]]
    v1 = vertices[triangles[:, 1]]
    v2 = vertices[triangles[:, 2]]
    areas = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
    facing = np.clip(normals[:, 2], 0.0, 1.0)
    weights = areas * np.where(facing >= min_normal_z, facing, 0.05 * facing)
    weights = np.maximum(weights, 1e-12)
    return weights


def _sample_weighted_triangles(
    mesh: o3d.geometry.TriangleMesh,
    *,
    point_count: int,
    weights: np.ndarray,
) -> np.ndarray:
    triangles = np.asarray(mesh.triangles, dtype=int)
    vertices = np.asarray(mesh.vertices, dtype=float)
    if triangles.shape[0] == 0 or weights.shape[0] != triangles.shape[0]:
        return np.zeros((0, 3), dtype=float)

    probs = weights / float(np.sum(weights))
    tri_indices = np.random.default_rng(0).choice(triangles.shape[0], size=point_count, replace=True, p=probs)
    tri_vertices = vertices[triangles[tri_indices]]
    r1 = np.random.default_rng(1).random(point_count)
    r2 = np.random.default_rng(2).random(point_count)
    sqrt_r1 = np.sqrt(r1)
    u = 1.0 - sqrt_r1
    v = sqrt_r1 * (1.0 - r2)
    w = sqrt_r1 * r2
    points = (
        tri_vertices[:, 0, :] * u[:, None]
        + tri_vertices[:, 1, :] * v[:, None]
        + tri_vertices[:, 2, :] * w[:, None]
    )
    return np.asarray(points, dtype=float)


def _load_stl_mesh_with_pyvista(path: Path) -> o3d.geometry.TriangleMesh:
    poly = pv.read(str(path)).triangulate()
    points = np.asarray(poly.points, dtype=float)
    faces = np.asarray(poly.faces, dtype=np.int64)
    if points.ndim != 2 or points.shape[1] != 3 or points.shape[0] == 0:
        raise ValueError(f"STL has no valid vertices: {path}")
    if faces.size == 0:
        raise ValueError(f"STL has no valid faces: {path}")
    face_rows = faces.reshape((-1, 4))
    if not np.all(face_rows[:, 0] == 3):
        raise ValueError(f"STL contains non-triangle faces after triangulation: {path}")
    mesh = o3d.geometry.TriangleMesh()
    mesh.vertices = o3d.utility.Vector3dVector(points)
    mesh.triangles = o3d.utility.Vector3iVector(face_rows[:, 1:4])
    return mesh
