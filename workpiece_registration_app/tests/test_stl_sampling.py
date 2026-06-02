from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

from registration_app.services.stl_sampling import sample_stl_surface_points, sample_stl_top_visible_points


def test_sample_stl_surface_points_accepts_binary_stl_with_non_utf8_header(tmp_path: Path) -> None:
    stl_path = tmp_path / "binary_part.stl"
    header = b"solid " + bytes([0xBC]) + b" binary-header"
    header = header.ljust(80, b"\0")
    triangle_count = struct.pack("<I", 1)
    normal = struct.pack("<3f", 0.0, 0.0, 1.0)
    v1 = struct.pack("<3f", 0.0, 0.0, 0.0)
    v2 = struct.pack("<3f", 1.0, 0.0, 0.0)
    v3 = struct.pack("<3f", 0.0, 1.0, 0.0)
    attr = struct.pack("<H", 0)
    stl_path.write_bytes(header + triangle_count + normal + v1 + v2 + v3 + attr)

    points = sample_stl_surface_points(stl_path, point_count=16)

    assert points.shape == (16, 3)


def test_sample_stl_surface_points_accepts_project_uppercase_workpiece_stl() -> None:
    stl_path = Path(__file__).resolve().parents[2] / "resources" / "stl" / "减速机支座B(2).STL"

    points = sample_stl_surface_points(stl_path, point_count=32)

    assert points.shape == (32, 3)


def test_sample_stl_top_visible_points_prefers_positive_z_faces(tmp_path: Path) -> None:
    stl_path = tmp_path / "slab.stl"
    header = b"solid slab".ljust(80, b"\0")
    triangle_count = struct.pack("<I", 2)
    top_tri = (
        struct.pack("<3f", 0.0, 0.0, 1.0)
        + struct.pack("<3f", 0.0, 0.0, 1.0)
        + struct.pack("<3f", 1.0, 0.0, 1.0)
        + struct.pack("<3f", 0.0, 1.0, 1.0)
        + struct.pack("<H", 0)
    )
    side_tri = (
        struct.pack("<3f", 1.0, 0.0, 0.0)
        + struct.pack("<3f", 0.0, 0.0, 0.0)
        + struct.pack("<3f", 0.0, 0.0, 1.0)
        + struct.pack("<3f", 0.0, 1.0, 0.0)
        + struct.pack("<H", 0)
    )
    stl_path.write_bytes(header + triangle_count + top_tri + side_tri)

    points = sample_stl_top_visible_points(stl_path, point_count=200, min_normal_z=0.2)

    assert points.shape == (200, 3)
    assert float(np.mean(points[:, 2])) > 0.5
