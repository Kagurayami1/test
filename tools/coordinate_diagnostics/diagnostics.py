from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class CandidateResult:
    name: str
    rmse_mm: float
    mean_error_mm: float
    max_error_mm: float
    transform_4x4: np.ndarray

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "rmse_mm": self.rmse_mm,
            "mean_error_mm": self.mean_error_mm,
            "max_error_mm": self.max_error_mm,
            "transform_4x4": self.transform_4x4.tolist(),
        }


@dataclass(frozen=True)
class DiagnosisReport:
    candidates: list[CandidateResult]

    @property
    def best(self) -> CandidateResult:
        if not self.candidates:
            raise ValueError("No candidates were evaluated.")
        return self.candidates[0]

    def to_dict(self) -> dict[str, object]:
        return {
            "best": self.best.to_dict(),
            "candidates": [candidate.to_dict() for candidate in self.candidates],
        }


def diagnose_coordinate_chain(
    *,
    camera_points: np.ndarray,
    base_points: np.ndarray,
    tcp_xyzrpy: tuple[float, float, float, float, float, float],
    handeye_matrix: np.ndarray,
) -> DiagnosisReport:
    source = _validated_points(camera_points, "camera_points")
    target = _validated_points(base_points, "base_points")
    if len(source) != len(target):
        raise ValueError("camera_points and base_points must contain the same number of rows.")

    handeye = _validated_homogeneous(handeye_matrix, "handeye_matrix")
    candidates: list[CandidateResult] = []
    for tcp_name, tcp_matrix in _tcp_candidates(tcp_xyzrpy):
        for handeye_name, handeye_candidate in (
            ("handeye", handeye),
            ("inv(handeye)", np.linalg.inv(handeye)),
        ):
            for axis_name, axis_matrix in _camera_axis_candidates():
                name = f"{tcp_name} @ {handeye_name}"
                if axis_name:
                    name = f"{name} @ {axis_name}"
                transform = tcp_matrix @ handeye_candidate @ axis_matrix
                candidates.append(_score_candidate(name, source, target, transform))

    candidates.sort(
        key=lambda result: (
            result.rmse_mm,
            result.max_error_mm,
            _candidate_priority(result.name),
            result.name,
        )
    )
    return DiagnosisReport(candidates=candidates)


def load_xyz_csv(path: str | Path) -> np.ndarray:
    rows: list[list[float]] = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        for raw in reader:
            if not raw or all(not item.strip() for item in raw):
                continue
            try:
                values = [float(item.strip()) for item in raw[:3]]
            except ValueError:
                if not rows:
                    continue
                raise
            if len(values) != 3:
                raise ValueError(f"CSV row must contain at least x,y,z: {raw}")
            rows.append(values)
    return _validated_points(np.asarray(rows, dtype=float), str(path))


def load_handeye_matrix(path: str | Path) -> np.ndarray:
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    numbers = _numbers_from_text(text)
    if len(numbers) != 16:
        raise ValueError(f"Hand-eye matrix must contain 16 numbers, got {len(numbers)}.")
    return _validated_homogeneous(np.asarray(numbers, dtype=float).reshape(4, 4), str(path))


def parse_tcp(value: str) -> tuple[float, float, float, float, float, float]:
    parts = [float(item.strip()) for item in value.split(",") if item.strip()]
    if len(parts) != 6:
        raise ValueError("--tcp must contain exactly 6 comma-separated values: x,y,z,rx,ry,rz")
    return tuple(parts)  # type: ignore[return-value]


def _score_candidate(
    name: str,
    source: np.ndarray,
    target: np.ndarray,
    transform: np.ndarray,
) -> CandidateResult:
    predicted = _transform_points(source, transform)
    errors = np.linalg.norm(predicted - target, axis=1)
    return CandidateResult(
        name=name,
        rmse_mm=float(np.sqrt(np.mean(np.square(errors)))),
        mean_error_mm=float(np.mean(errors)),
        max_error_mm=float(np.max(errors)),
        transform_4x4=np.asarray(transform, dtype=float),
    )


def _tcp_candidates(
    tcp_xyzrpy: tuple[float, float, float, float, float, float],
) -> list[tuple[str, np.ndarray]]:
    x, y, z, rx, ry, rz = tcp_xyzrpy
    return [
        ("tcp_xyz_extrinsic_deg", _homogeneous_from_xyzrpy((x, y, z, rx, ry, rz), degrees=True)),
        ("tcp_xyz_extrinsic_rad", _homogeneous_from_xyzrpy((x, y, z, rx, ry, rz), degrees=False)),
        ("tcp_translation_only", _translation_matrix((x, y, z))),
    ]


def _candidate_priority(name: str) -> int:
    priority = 0
    if "tcp_xyz_extrinsic_deg" in name:
        priority += 0
    elif "tcp_xyz_extrinsic_rad" in name:
        priority += 10
    elif "tcp_translation_only" in name:
        priority += 20

    if "inv(handeye)" in name:
        priority += 1
    if "camera_" in name:
        priority += 2
    return priority


def _camera_axis_candidates() -> list[tuple[str, np.ndarray]]:
    candidates = [("", np.eye(4, dtype=float))]
    for degrees in (90.0, -90.0, 180.0):
        candidates.append((f"camera_yaw_{degrees:g}", _axis_rotation_z(degrees)))
    for axis in range(3):
        flip = np.eye(4, dtype=float)
        flip[axis, axis] = -1.0
        candidates.append((f"camera_flip_{'xyz'[axis]}", flip))
    return candidates


def _homogeneous_from_xyzrpy(
    xyzrpy: Iterable[float],
    *,
    degrees: bool,
) -> np.ndarray:
    values = np.asarray(list(xyzrpy), dtype=float)
    rx, ry, rz = values[3], values[4], values[5]
    if degrees:
        rx, ry, rz = math.radians(rx), math.radians(ry), math.radians(rz)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    r_x = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]], dtype=float)
    r_y = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=float)
    r_z = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]], dtype=float)
    transform = np.eye(4, dtype=float)
    transform[:3, :3] = r_z @ r_y @ r_x
    transform[:3, 3] = values[:3]
    return transform


def _translation_matrix(xyz: tuple[float, float, float]) -> np.ndarray:
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = xyz
    return transform


def _axis_rotation_z(degrees: float) -> np.ndarray:
    angle = math.radians(degrees)
    c, s = math.cos(angle), math.sin(angle)
    transform = np.eye(4, dtype=float)
    transform[:3, :3] = np.array(
        [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]],
        dtype=float,
    )
    return transform


def _transform_points(points: np.ndarray, transform: np.ndarray) -> np.ndarray:
    homogeneous = np.column_stack([points, np.ones(len(points), dtype=float)])
    return (homogeneous @ transform.T)[:, :3]


def _validated_points(points: np.ndarray, label: str) -> np.ndarray:
    arr = np.asarray(points, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 3 or len(arr) == 0:
        raise ValueError(f"{label} must be a non-empty Nx3 array.")
    if not np.isfinite(arr).all():
        raise ValueError(f"{label} contains non-finite values.")
    return arr


def _validated_homogeneous(matrix: np.ndarray, label: str) -> np.ndarray:
    arr = np.asarray(matrix, dtype=float)
    if arr.shape != (4, 4):
        raise ValueError(f"{label} must be 4x4.")
    if not np.isfinite(arr).all():
        raise ValueError(f"{label} contains non-finite values.")
    if not np.allclose(arr[3, :], [0.0, 0.0, 0.0, 1.0], atol=1e-9):
        raise ValueError(f"{label} last row must be [0, 0, 0, 1].")
    return arr


def _numbers_from_text(text: str) -> list[float]:
    values: list[float] = []
    for token in text.replace(",", " ").split():
        try:
            values.append(float(token))
        except ValueError:
            continue
    return values
