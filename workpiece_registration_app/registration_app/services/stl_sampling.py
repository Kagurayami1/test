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
