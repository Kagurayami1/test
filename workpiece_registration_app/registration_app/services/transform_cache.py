from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from registration_app.services.coordinate_transform import validate_rigid_transform


SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class TransformCache:
    label: str
    transform_4x4: np.ndarray
    path: Path


def save_transform_cache(
    transform_4x4: np.ndarray,
    output_path: Path,
    *,
    label: str = "coarse",
) -> Path:
    matrix = _validated_transform(transform_4x4)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "label": str(label),
        "transform_4x4": [[float(value) for value in row] for row in matrix.tolist()],
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_transform_cache(path: Path) -> TransformCache:
    cache_path = Path(path)
    if not cache_path.is_file():
        raise FileNotFoundError(f"Transform cache does not exist: {cache_path}")
    data = json.loads(cache_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Transform cache must contain a JSON object.")
    schema_version = int(data.get("schema_version", 0))
    if schema_version != SCHEMA_VERSION:
        raise ValueError(f"Unsupported transform cache schema_version: {schema_version}")
    matrix = _validated_transform(data.get("transform_4x4"))
    return TransformCache(
        label=str(data.get("label", "coarse")),
        transform_4x4=matrix,
        path=cache_path,
    )


def _validated_transform(value: Any) -> np.ndarray:
    matrix = np.asarray(value, dtype=float)
    if not validate_rigid_transform(matrix):
        raise ValueError("Expected a valid 4x4 rigid transform.")
    return matrix
