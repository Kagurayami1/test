from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
import pytest

from weld_regen_tool.regenerate import regenerate_welds_document
from weld_regen_tool.stl_mesh import StlMesh


def _write_minimal_stl(path: Path) -> None:
    """Two triangles sharing an edge along X at z=0 (normals +Y and +Z)."""
    triangles = [
        (
            np.array([0.0, 0.0, 1.0]),
            np.array([0.0, 0.0, 0.0]),
            np.array([10.0, 0.0, 0.0]),
            np.array([0.0, 10.0, 0.0]),
        ),
        (
            np.array([1.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 0.0]),
            np.array([10.0, 0.0, 0.0]),
            np.array([0.0, 0.0, 10.0]),
        ),
    ]
    with path.open("wb") as handle:
        handle.write(b"\0" * 80)
        handle.write(struct.pack("<I", len(triangles)))
        for normal, v0, v1, v2 in triangles:
            handle.write(struct.pack("<3f", *normal))
            handle.write(struct.pack("<3f", *v0))
            handle.write(struct.pack("<3f", *v1))
            handle.write(struct.pack("<3f", *v2))
            handle.write(struct.pack("<H", 0))


def test_stl_mesh_finds_manifold_edge(tmp_path: Path) -> None:
    stl_path = tmp_path / "corner.stl"
    _write_minimal_stl(stl_path)
    mesh = StlMesh.from_path(stl_path)
    assert len(mesh.manifold_edges) == 1


def test_regenerate_welds_document_updates_invalid_normals(tmp_path: Path) -> None:
    stl_path = tmp_path / "corner.stl"
    welds_path = tmp_path / "corner.welds.json"
    _write_minimal_stl(stl_path)
    welds_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "model_id": "corner",
                "unit": "mm",
                "welds": [
                    {
                        "weld_id": "W0001",
                        "polyline_points_cad": [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]],
                        "face_normal_a": [0.0, 0.0, -1.0],
                        "face_normal_b": [0.0, 0.0, 1.0],
                        "bisector_normal_45deg": [],
                        "meta": {"warnings": ["bisector_normal_invalid"]},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    document, summaries = regenerate_welds_document(stl_path, welds_path, distance_tol_mm=2.0)

    assert summaries[0].status == "accepted"
    weld = document["welds"][0]
    assert weld["bisector_normal_45deg"]
    assert "bisector_normal_invalid" not in weld["meta"]["warnings"]
    bisector = np.asarray(weld["bisector_normal_45deg"], dtype=float)
    assert float(np.linalg.norm(bisector)) == pytest.approx(1.0, abs=1e-6)
