from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from welding_app.backend.vision.math_utils import (
    is_valid_homogeneous_matrix,
    project_to_rotation_matrix,
    validate_rotation_matrix,
)


_NUMBER_RE = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def load_handeye_matrix(path: str | Path) -> np.ndarray:
    """Load a hand-eye matrix compatible with 3d_reconstruction configs.

    Supported formats:
    - legacy EHMatrix.txt: 16 numeric values, row-major, one value per line or whitespace/comma separated
    - recon_gui config block: HANDEYE + 4 CSV rows + END_HANDEYE
    """
    matrix_path = Path(path)
    if not matrix_path.exists():
        raise FileNotFoundError(f"Hand-eye matrix file not found: {matrix_path}")

    text = matrix_path.read_text(encoding="utf-8", errors="ignore")
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    if any(line.upper() == "HANDEYE" for line in lines):
        return _load_handeye_block(lines)
    return _load_legacy_16_numbers(text)


def _load_handeye_block(lines: list[str]) -> np.ndarray:
    start = next(i for i, line in enumerate(lines) if line.upper() == "HANDEYE") + 1
    rows: list[list[float]] = []
    for line in lines[start:]:
        if line.upper() == "END_HANDEYE":
            break
        rows.append(_parse_row(line, expected_count=4))
        if len(rows) == 4:
            break
    if len(rows) != 4:
        raise ValueError("HANDEYE block must contain exactly 4 rows.")
    return _validated_matrix(np.array(rows, dtype=float))


def _load_legacy_16_numbers(text: str) -> np.ndarray:
    values = [float(match.group(0)) for match in _NUMBER_RE.finditer(text)]
    if len(values) != 16:
        raise ValueError(f"Legacy hand-eye matrix must contain 16 numbers, got {len(values)}.")
    return _validated_matrix(np.array(values, dtype=float).reshape(4, 4))


def _parse_row(line: str, *, expected_count: int) -> list[float]:
    values = [float(match.group(0)) for match in _NUMBER_RE.finditer(line)]
    if len(values) != expected_count:
        raise ValueError(f"Expected {expected_count} numeric values, got {len(values)}: {line}")
    return values


def _validated_matrix(matrix: np.ndarray) -> np.ndarray:
    if not is_valid_homogeneous_matrix(matrix):
        raise ValueError("Invalid homogeneous matrix: last row must be [0, 0, 0, 1].")

    rotation = matrix[:3, :3]
    if validate_rotation_matrix(rotation):
        return matrix

    ortho_err = float(np.max(np.abs(rotation.T @ rotation - np.eye(3))))
    det_err = float(abs(np.linalg.det(rotation) - 1.0))
    if ortho_err > 5e-3 or det_err > 5e-3:
        raise ValueError("Invalid hand-eye rotation matrix: not orthonormal or determinant != 1.")

    repaired = matrix.copy()
    repaired[:3, :3] = project_to_rotation_matrix(rotation)
    if not validate_rotation_matrix(repaired[:3, :3]):
        raise ValueError("Invalid hand-eye rotation matrix: auto repair failed.")
    return repaired

