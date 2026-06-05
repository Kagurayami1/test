from __future__ import annotations

import json

from welding_app.services.registered_workpiece_weld_tasks import weld_tasks_for_registered_workpiece


def test_weld_tasks_for_registered_workpiece_loads_sidecar_json(tmp_path) -> None:
    stl_path = tmp_path / "part.STL"
    stl_path.write_text("solid part\nendsolid part\n", encoding="utf-8")
    welds_path = tmp_path / "part.welds.json"
    welds_path.write_text(
        json.dumps(
            {
                "unit": "mm",
                "welds": [
                    {
                        "weld_id": "W0001",
                        "status": "accepted",
                        "polyline_points_cad": [[0, 0, 0], [10, 0, 0]],
                    },
                    {
                        "weld_id": "W0002",
                        "status": "accepted",
                        "polyline_points_cad": [[0, 1, 0], [10, 1, 0]],
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    tasks = weld_tasks_for_registered_workpiece(stl_path)

    assert [task.seam_id for task in tasks] == ["W0001", "W0002"]
    assert all(task.status == "待执行" for task in tasks)
    assert all(task.process_no == "WPS-001" for task in tasks)
    assert tasks[0].selected is True
    assert tasks[1].selected is False
