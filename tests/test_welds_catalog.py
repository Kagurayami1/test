from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from welding_app.io.welds_catalog import load_welds_for_workpiece


def test_load_welds_for_workpiece_reads_pose_normals(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    welds_path = stl_path.with_suffix(".welds.json")
    welds_path.write_text(
        json.dumps(
            {
                "welds": [
                    {
                        "weld_id": "W0001",
                        "polyline_points_cad": [[0, 0, 0], [10, 0, 0]],
                        "face_normal_a": [0, 0, 1],
                        "face_normal_b": [0, 1, 0],
                        "bisector_normal_45deg": [0, 0.70710678, 0.70710678],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    seams = load_welds_for_workpiece(stl_path)

    assert seams is not None
    assert seams[0].weld_id == "W0001"
    np.testing.assert_allclose(seams[0].face_normal_a, [0.0, 0.0, 1.0])
    np.testing.assert_allclose(seams[0].face_normal_b, [0.0, 1.0, 0.0])
    np.testing.assert_allclose(
        seams[0].bisector_normal_45deg,
        [0.0, 0.70710678, 0.70710678],
    )
