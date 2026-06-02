from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


SUPPORTED_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class WorkpieceRegistrationMetrics:
    coarse_method: str
    fine_method: str
    fitness: float
    rmse_mm: float
    source_point_count: int
    sampled_stl_point_count: int
    duration_ms: int


@dataclass(frozen=True)
class LoadedWorkpiecePoseResult:
    workpiece_id: str
    workpiece_name: str
    stl_path: Path
    frame: str
    transform_4x4: np.ndarray
    pos_mm: list[float]
    quat_wxyz: list[float]
    registration: WorkpieceRegistrationMetrics


def load_workpiece_pose_result(path: Path) -> LoadedWorkpiecePoseResult:
    json_path = Path(path)
    if not json_path.is_file():
        raise FileNotFoundError(f"Pose result JSON does not exist: {json_path}")

    data = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Pose result JSON must contain an object.")

    schema_version = int(_required(data, "schema_version"))
    if schema_version != SUPPORTED_SCHEMA_VERSION:
        raise ValueError(f"Unsupported pose result schema_version: {schema_version}")

    frame = str(_required(data, "frame"))
    if frame != "robot_base":
        raise ValueError("Pose result frame must be robot_base.")

    stl_path = Path(str(_required(data, "stl_path")))
    if not stl_path.is_file():
        raise FileNotFoundError(f"STL file does not exist: {stl_path}")

    transform = np.asarray(_required(data, "transform_4x4"), dtype=float)
    if not _is_valid_rigid_transform(transform):
        raise ValueError("Pose result transform_4x4 is not a valid rigid transform.")

    pos_mm = _float_list(_required(data, "pos_mm"), "pos_mm", 3)
    quat_wxyz = _float_list(_required(data, "quat_wxyz"), "quat_wxyz", 4)
    registration = _registration_metrics(_required(data, "registration"))

    return LoadedWorkpiecePoseResult(
        workpiece_id=str(_required(data, "workpiece_id")),
        workpiece_name=str(_required(data, "workpiece_name")),
        stl_path=stl_path,
        frame=frame,
        transform_4x4=transform,
        pos_mm=pos_mm,
        quat_wxyz=quat_wxyz,
        registration=registration,
    )


def _required(data: dict[str, Any], key: str) -> Any:
    if key not in data:
        raise ValueError(f"Pose result missing required field: {key}")
    return data[key]


def _float_list(value: Any, field: str, length: int) -> list[float]:
    if not isinstance(value, list) or len(value) != length:
        raise ValueError(f"Pose result {field} must be a list of length {length}.")
    values = [float(item) for item in value]
    if not np.isfinite(values).all():
        raise ValueError(f"Pose result {field} contains non-finite values.")
    return values


def _registration_metrics(value: Any) -> WorkpieceRegistrationMetrics:
    if not isinstance(value, dict):
        raise ValueError("Pose result registration must contain an object.")
    return WorkpieceRegistrationMetrics(
        coarse_method=str(_required(value, "coarse_method")),
        fine_method=str(_required(value, "fine_method")),
        fitness=float(_required(value, "fitness")),
        rmse_mm=float(_required(value, "rmse_mm")),
        source_point_count=int(_required(value, "source_point_count")),
        sampled_stl_point_count=int(_required(value, "sampled_stl_point_count")),
        duration_ms=int(_required(value, "duration_ms")),
    )


def _is_valid_rigid_transform(matrix: np.ndarray, atol: float = 1e-6) -> bool:
    if matrix.shape != (4, 4):
        return False
    if not np.isfinite(matrix).all():
        return False
    if not np.allclose(matrix[3, :], np.array([0.0, 0.0, 0.0, 1.0]), atol=atol):
        return False
    rotation = matrix[:3, :3]
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=atol):
        return False
    return bool(np.isclose(np.linalg.det(rotation), 1.0, atol=atol))
