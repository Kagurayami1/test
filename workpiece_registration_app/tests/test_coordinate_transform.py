from __future__ import annotations

import numpy as np

from registration_app.services.coordinate_transform import (
    apply_transform,
    matrix_to_pos_quat_wxyz,
    validate_rigid_transform,
)


def test_validate_rigid_transform_accepts_identity() -> None:
    assert validate_rigid_transform(np.eye(4))


def test_validate_rigid_transform_rejects_bad_last_row() -> None:
    matrix = np.eye(4)
    matrix[3, 3] = 2.0

    assert not validate_rigid_transform(matrix)


def test_matrix_to_pos_quat_wxyz_identity() -> None:
    matrix = np.eye(4)
    matrix[:3, 3] = [1.0, 2.0, 3.0]

    pos, quat = matrix_to_pos_quat_wxyz(matrix)

    assert pos == [1.0, 2.0, 3.0]
    assert quat == [1.0, 0.0, 0.0, 0.0]


def test_apply_transform_moves_points() -> None:
    matrix = np.eye(4)
    matrix[:3, 3] = [10.0, -5.0, 2.0]
    points = np.array([[0.0, 0.0, 0.0], [1.0, 2.0, 3.0]], dtype=float)

    transformed = apply_transform(points, matrix)

    np.testing.assert_allclose(transformed, [[10.0, -5.0, 2.0], [11.0, -3.0, 5.0]])
