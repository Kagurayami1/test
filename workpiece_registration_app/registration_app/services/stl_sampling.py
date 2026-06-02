from __future__ import annotations

from pathlib import Path

import numpy as np
import open3d as o3d


def load_stl_mesh(path: Path) -> o3d.geometry.TriangleMesh:
    mesh = o3d.io.read_triangle_mesh(str(path))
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
