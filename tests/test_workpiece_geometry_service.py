from __future__ import annotations

from pathlib import Path

from welding_app.io.stl_catalog import StlCatalogEntry
from welding_app.services.workpiece_geometry import resolve_workpiece_geometry


def _entry(path: Path, *, kind: str) -> StlCatalogEntry:
    return StlCatalogEntry(
        path=path,
        name=path.stem,
        category="default",
        subcategory="",
        size_bytes=0,
        modified_ts=0.0,
        kind=kind,
    )


def test_resolve_workpiece_geometry_returns_point_cloud_plan(tmp_path) -> None:
    path = tmp_path / "part.pcd"

    plan = resolve_workpiece_geometry(_entry(path, kind="pcd"))

    assert plan.kind == "pcd"
    assert plan.path == path
    assert plan.translation_mm is None


def test_resolve_workpiece_geometry_returns_stl_plan(tmp_path) -> None:
    path = tmp_path / "part.stl"
    path.write_bytes(
        b"0" * 80
        + (1).to_bytes(4, byteorder="little")
        + b"\x00" * 50
    )

    plan = resolve_workpiece_geometry(_entry(path, kind="stl"))

    assert plan.kind == "stl"
    assert plan.path == path
