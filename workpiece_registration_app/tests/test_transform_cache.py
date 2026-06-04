from __future__ import annotations

import numpy as np
import pytest

from registration_app.services.transform_cache import load_transform_cache, save_transform_cache


def test_save_and_load_transform_cache_roundtrip(tmp_path) -> None:
    matrix = np.eye(4, dtype=float)
    matrix[:3, 3] = [12.0, -3.5, 8.25]
    path = tmp_path / "coarse_matrix.json"

    saved = save_transform_cache(matrix, path, label="coarse")
    loaded = load_transform_cache(saved)

    assert loaded.label == "coarse"
    np.testing.assert_allclose(loaded.transform_4x4, matrix)


def test_load_transform_cache_rejects_invalid_rigid_matrix(tmp_path) -> None:
    path = tmp_path / "bad_matrix.json"
    path.write_text(
        '{"schema_version": 1, "label": "bad", "transform_4x4": [[1,0,0,0],[0,1,0,0],[0,0,2,0],[0,0,0,1]]}',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="valid 4x4 rigid transform"):
        load_transform_cache(path)
