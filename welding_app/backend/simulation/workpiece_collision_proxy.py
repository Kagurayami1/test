from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class WorkpieceCollisionPart:
    name: str
    geom_type: str
    pos_m: tuple[float, float, float]
    quat_wxyz: tuple[float, float, float, float]
    size_m: tuple[float, float, float]


@dataclass(frozen=True)
class WorkpieceCollisionProxy:
    source_path: Path
    units: str
    parts: tuple[WorkpieceCollisionPart, ...]


def default_proxy_path_for_stl(stl_path: Path) -> Path:
    path = Path(stl_path)
    return path.with_suffix(".collision.json")


def load_workpiece_collision_proxy(path: Path) -> WorkpieceCollisionProxy:
    source_path = Path(path)
    data = json.loads(source_path.read_text(encoding="utf-8"))
    units = str(data.get("units", "mm")).lower()
    scale = _unit_scale_to_meters(units)
    raw_parts = data.get("parts")
    if not isinstance(raw_parts, list) or not raw_parts:
        raise ValueError("Workpiece collision proxy must contain at least one part.")

    parts = tuple(_parse_part(item, scale=scale) for item in raw_parts)
    return WorkpieceCollisionProxy(source_path=source_path, units=units, parts=parts)


def _parse_part(data: Any, *, scale: float) -> WorkpieceCollisionPart:
    if not isinstance(data, dict):
        raise ValueError("Workpiece collision proxy part must be an object.")
    geom_type = str(data.get("type", "")).lower()
    if geom_type != "box":
        raise ValueError(f"Unsupported workpiece collision proxy shape: {geom_type!r}.")

    name = str(data.get("name") or "part").strip()
    if not name:
        raise ValueError("Workpiece collision proxy part name cannot be empty.")

    pos = _triple(data.get("pos"), field_name=f"{name}.pos")
    quat = _quat(data.get("quat"), field_name=f"{name}.quat")
    size = _triple(data.get("size"), field_name=f"{name}.size")
    if any(value <= 0.0 for value in size):
        raise ValueError(f"Workpiece collision proxy part {name!r} size must be positive.")

    return WorkpieceCollisionPart(
        name=name,
        geom_type=geom_type,
        pos_m=tuple(float(value) * scale for value in pos),
        quat_wxyz=quat,
        size_m=tuple(float(value) * scale * 0.5 for value in size),
    )


def _unit_scale_to_meters(units: str) -> float:
    if units == "mm":
        return 0.001
    if units in {"m", "meter", "meters"}:
        return 1.0
    raise ValueError(f"Unsupported workpiece collision proxy units: {units!r}.")


def _triple(value: Any, *, field_name: str) -> tuple[float, float, float]:
    if not isinstance(value, list | tuple) or len(value) != 3:
        raise ValueError(f"{field_name} must contain three numbers.")
    return (float(value[0]), float(value[1]), float(value[2]))


def _quat(value: Any, *, field_name: str) -> tuple[float, float, float, float]:
    if not isinstance(value, list | tuple) or len(value) != 4:
        raise ValueError(f"{field_name} must contain four numbers.")
    return (float(value[0]), float(value[1]), float(value[2]), float(value[3]))
