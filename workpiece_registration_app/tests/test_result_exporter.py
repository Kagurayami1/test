from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from registration_app.models import RegistrationMetrics, WorkpiecePoseResult
from registration_app.services.result_exporter import save_pose_result


def test_save_pose_result_writes_schema_v1(tmp_path: Path) -> None:
    stl_path = tmp_path / "part.stl"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    result = WorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl_path,
        transform_4x4=np.eye(4),
        metrics=RegistrationMetrics(
            coarse_method="manual",
            fine_method="icp_point_to_plane",
            fitness=1.0,
            rmse_mm=0.0,
            source_point_count=8,
            sampled_stl_point_count=8,
            duration_ms=10,
        ),
        capture_tcp_xyzrpy_mm_deg=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    )

    out_path = save_pose_result(result, tmp_path / "pose.json")

    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert data["frame"] == "camera"
    assert data["workpiece_id"] == "WPS-001"
    assert data["capture_tcp_xyzrpy_mm_deg"] == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    assert data["pos_mm"] == [0.0, 0.0, 0.0]
    assert data["quat_wxyz"] == [1.0, 0.0, 0.0, 0.0]
    assert data["registration"]["fitness"] == 1.0
    assert data["simulation"]["collision_enabled"] is True
