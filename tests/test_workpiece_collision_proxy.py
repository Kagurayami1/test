from __future__ import annotations

import json
from pathlib import Path

import pytest

from welding_app.backend.simulation.workpiece_collision_proxy import (
    WorkpieceCollisionProxy,
    default_proxy_path_for_stl,
    load_workpiece_collision_proxy,
)


def test_default_proxy_path_uses_same_stem_as_stl() -> None:
    stl = Path("resources/stl/part.STL")

    assert default_proxy_path_for_stl(stl) == Path("resources/stl/part.collision.json")


def test_load_workpiece_collision_proxy_accepts_box_plate_entries(tmp_path: Path) -> None:
    proxy_path = tmp_path / "part.collision.json"
    proxy_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "units": "mm",
                "parts": [
                    {
                        "name": "base_plate",
                        "type": "box",
                        "pos": [10.0, 20.0, 30.0],
                        "quat": [1.0, 0.0, 0.0, 0.0],
                        "size": [100.0, 40.0, 6.0],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    proxy = load_workpiece_collision_proxy(proxy_path)

    assert isinstance(proxy, WorkpieceCollisionProxy)
    assert proxy.units == "mm"
    assert len(proxy.parts) == 1
    assert proxy.parts[0].name == "base_plate"
    assert proxy.parts[0].size_m == (0.05, 0.02, 0.003)
    assert proxy.parts[0].pos_m == (0.01, 0.02, 0.03)


def test_load_workpiece_collision_proxy_rejects_missing_parts(tmp_path: Path) -> None:
    proxy_path = tmp_path / "bad.collision.json"
    proxy_path.write_text(json.dumps({"schema_version": 1, "parts": []}), encoding="utf-8")

    with pytest.raises(ValueError, match="at least one"):
        load_workpiece_collision_proxy(proxy_path)


def test_load_workpiece_collision_proxy_rejects_unsupported_shape(tmp_path: Path) -> None:
    proxy_path = tmp_path / "bad.collision.json"
    proxy_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "parts": [
                    {
                        "name": "mesh_like",
                        "type": "mesh",
                        "pos": [0, 0, 0],
                        "quat": [1, 0, 0, 0],
                        "size": [1, 1, 1],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Unsupported"):
        load_workpiece_collision_proxy(proxy_path)
