"""Binary STL mesh loader and manifold-edge adjacency for weld face inference."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

_VERTEX_QUANT = 1e-4  # mm grid for edge keys


def _quantize(point: np.ndarray) -> tuple[int, int, int]:
    scaled = np.round(np.asarray(point, dtype=np.float64) / _VERTEX_QUANT).astype(np.int64)
    return int(scaled[0]), int(scaled[1]), int(scaled[2])


def _edge_key(a: tuple[int, int, int], b: tuple[int, int, int]) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    return (a, b) if a <= b else (b, a)


def _unit(vector: np.ndarray) -> np.ndarray | None:
    arr = np.asarray(vector, dtype=np.float64).reshape(3)
    norm = float(np.linalg.norm(arr))
    if not np.isfinite(norm) or norm <= 1e-12:
        return None
    return arr / norm


def _triangle_normal(v0: np.ndarray, v1: np.ndarray, v2: np.ndarray) -> np.ndarray | None:
    cross = np.cross(v1 - v0, v2 - v0)
    return _unit(cross)


@dataclass(frozen=True)
class ManifoldEdge:
    v0: np.ndarray
    v1: np.ndarray
    normal_a: np.ndarray
    normal_b: np.ndarray
  # triangle indices for debugging
    tri_a: int
    tri_b: int

    @property
    def midpoint(self) -> np.ndarray:
        return 0.5 * (self.v0 + self.v1)

    @property
    def direction(self) -> np.ndarray | None:
        return _unit(self.v1 - self.v0)


@dataclass
class StlMesh:
    vertices_by_key: dict[tuple[int, int, int], np.ndarray]
    triangle_vertices: list[tuple[np.ndarray, np.ndarray, np.ndarray]]
    triangle_normals: list[np.ndarray]
    manifold_edges: list[ManifoldEdge]

    @classmethod
    def from_path(cls, stl_path: Path, *, translation_mm: np.ndarray | None = None) -> StlMesh:
        shift = np.zeros(3, dtype=np.float64)
        if translation_mm is not None:
            shift = np.asarray(translation_mm, dtype=np.float64).reshape(3)
        data = Path(stl_path).read_bytes()
        if len(data) < 84:
            raise ValueError(f"STL 文件过短：{stl_path}")
        triangle_count = struct.unpack_from("<I", data, 80)[0]
        if triangle_count <= 0:
            raise ValueError(f"STL 无三角面：{stl_path}")

        vertices_by_key: dict[tuple[int, int, int], np.ndarray] = {}
        triangle_vertices: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
        triangle_normals: list[np.ndarray] = []

        for index in range(triangle_count):
            offset = 84 + index * 50
            if offset + 50 > len(data):
                break
            nx, ny, nz = struct.unpack_from("<3f", data, offset)
            v0 = np.array(struct.unpack_from("<3f", data, offset + 12), dtype=np.float64) + shift
            v1 = np.array(struct.unpack_from("<3f", data, offset + 24), dtype=np.float64) + shift
            v2 = np.array(struct.unpack_from("<3f", data, offset + 36), dtype=np.float64) + shift

            for vertex in (v0, v1, v2):
                key = _quantize(vertex)
                vertices_by_key.setdefault(key, vertex)

            computed = _triangle_normal(v0, v1, v2)
            if computed is None:
                computed = _unit(np.array([nx, ny, nz], dtype=np.float64))
            if computed is None:
                continue
            triangle_vertices.append((v0, v1, v2))
            triangle_normals.append(computed)

        edge_map: dict[tuple[tuple[int, int, int], tuple[int, int, int]], list[tuple[int, np.ndarray]]] = {}
        for tri_idx, (v0, v1, v2) in enumerate(triangle_vertices):
            keys = [_quantize(v0), _quantize(v1), _quantize(v2)]
            verts = [v0, v1, v2]
            for i in range(3):
                j = (i + 1) % 3
                k = (i + 2) % 3
                ek = _edge_key(keys[i], keys[j])
                edge_map.setdefault(ek, []).append((tri_idx, verts[k]))

        manifold_edges: list[ManifoldEdge] = []
        for (ka, kb), adj in edge_map.items():
            if len(adj) != 2:
                continue
            (tri_a, _), (tri_b, _) = adj
            na = triangle_normals[tri_a]
            nb = triangle_normals[tri_b]
            if float(np.dot(na, nb)) > 0.999:
                continue
            v0 = vertices_by_key[ka]
            v1 = vertices_by_key[kb]
            manifold_edges.append(
                ManifoldEdge(v0=v0, v1=v1, normal_a=na, normal_b=nb, tri_a=tri_a, tri_b=tri_b)
            )

        return cls(
            vertices_by_key=vertices_by_key,
            triangle_vertices=triangle_vertices,
            triangle_normals=triangle_normals,
            manifold_edges=manifold_edges,
        )

    @property
    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        if not self.triangle_vertices:
            raise ValueError("空网格")
        points = np.vstack([v for tri in self.triangle_vertices for v in tri])
        return points.min(axis=0), points.max(axis=0)
