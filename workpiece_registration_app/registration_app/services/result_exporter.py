from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from registration_app.models import WorkpiecePoseResult
from registration_app.services.coordinate_transform import matrix_to_pos_quat_wxyz


SCHEMA_VERSION = 1


def pose_result_to_dict(result: WorkpiecePoseResult) -> dict[str, Any]:
    pos_mm, quat_wxyz = matrix_to_pos_quat_wxyz(result.transform_4x4)
    metrics = result.metrics
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "workpiece_id": result.workpiece_id,
        "workpiece_name": result.workpiece_name,
        "stl_path": str(Path(result.stl_path)),
        "frame": result.frame,
        "transform_4x4": [[float(v) for v in row] for row in result.transform_4x4.tolist()],
        "pos_mm": pos_mm,
        "quat_wxyz": quat_wxyz,
        "registration": {
            "coarse_method": metrics.coarse_method,
            "fine_method": metrics.fine_method,
            "fitness": float(metrics.fitness),
            "rmse_mm": float(metrics.rmse_mm),
            "global_fitness": float(metrics.global_fitness),
            "global_rmse_mm": float(metrics.global_rmse_mm),
            "source_point_count": int(metrics.source_point_count),
            "sampled_stl_point_count": int(metrics.sampled_stl_point_count),
            "duration_ms": int(metrics.duration_ms),
        },
        "simulation": {
            "collision_enabled": True,
        },
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    if result.capture_tcp_xyzrpy_mm_deg is not None:
        payload["capture_tcp_xyzrpy_mm_deg"] = [
            float(v) for v in result.capture_tcp_xyzrpy_mm_deg
        ]
    return payload


def save_pose_result(result: WorkpiecePoseResult, output_path: Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = pose_result_to_dict(result)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
