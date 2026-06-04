from __future__ import annotations

from pathlib import Path

from welding_app.io.welds_catalog import load_welds_for_workpiece
from welding_app.widgets.weld_task_panel import WeldTask


def weld_tasks_for_registered_workpiece(stl_path: Path) -> list[WeldTask]:
    seams = load_welds_for_workpiece(Path(stl_path))
    if not seams:
        return []
    return [
        WeldTask(
            seam_id=seam.weld_id,
            selected=index == 0,
            status="待执行",
            process_no="WPS-001",
        )
        for index, seam in enumerate(seams)
    ]
