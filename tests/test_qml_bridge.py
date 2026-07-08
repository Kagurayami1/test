from __future__ import annotations

from PySide6.QtCore import QCoreApplication

from welding_app.qml_bridge import AppBridge, DeviceBridge, LogModel, TaskExecutionBridge, WorkpieceBridge


def _app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _role_value(model, row: int, role_name: str):
    roles = {bytes(value).decode("utf-8"): role for role, value in model.roleNames().items()}
    return model.data(model.index(row, 0), roles[role_name])


def test_app_bridge_switches_known_pages() -> None:
    _app()
    bridge = AppBridge()

    assert bridge.currentPage == "task-exec"
    bridge.switchPage("workpiece-mgr")
    assert bridge.currentPage == "workpiece-mgr"
    assert bridge.currentPageTitle == "工件管理"

    bridge.switchPage("device-mgr")
    assert bridge.currentPage == "device-mgr"
    assert bridge.currentPageTitle == "设备管理"

    bridge.switchPage("global-params-welding")
    assert bridge.currentPage == "global-params-welding"

    bridge.switchPage("report")
    assert bridge.currentPage == "report"

    bridge.switchPage("unknown")
    assert bridge.currentPage == "report"


def test_task_execution_bridge_exposes_weld_task_model() -> None:
    _app()
    logs = LogModel()
    bridge = TaskExecutionBridge(logs)

    assert bridge.weldTaskModel.rowCount() == 8
    assert _role_value(bridge.weldTaskModel, 0, "seamId") == "W001"
    assert _role_value(bridge.weldTaskModel, 0, "active") is True

    bridge.selectTask(2)
    assert _role_value(bridge.weldTaskModel, 0, "active") is False
    assert _role_value(bridge.weldTaskModel, 2, "active") is True

    total = bridge.weldTaskModel.rowCount()

    bridge.selectAllTasks(True)
    assert all(row["selected"] for row in bridge.weldTaskModel.rows())
    assert bridge.selectedSummary == f"已选择: {total} / {total}"
    assert bridge.selectedProgressPercent == 100
    assert bridge.selectedProgressPercentText == "任务进度: 100%"

    bridge.setTaskSelected(0, False)
    expected_selected = total - 1
    expected_percent = int(expected_selected / max(1, total) * 100)
    assert bridge.selectedSummary == f"已选择: {expected_selected} / {total}"
    assert bridge.selectedProgressPercent == expected_percent
    assert bridge.selectedProgressPercentText == f"任务进度: {expected_percent}%"
    assert logs.rowCount() >= 4


def test_workpiece_bridge_scans_stl_and_pcd(tmp_path) -> None:
    _app()
    (tmp_path / "part_a.stl").write_text("solid part_a\nendsolid part_a\n", encoding="utf-8")
    (tmp_path / "cloud_a.pcd").write_text("# .PCD v0.7\nDATA ascii\n", encoding="utf-8")
    (tmp_path / "part_a.welds.json").write_text(
        '{"unit":"mm","welds":[{"weld_id":"W001","polyline_points_cad":[[0,0,0],[1,0,0]]}]}',
        encoding="utf-8",
    )

    bridge = WorkpieceBridge(tmp_path)

    assert bridge.workpieceModel.rowCount() == 2
    category_names = {
        _role_value(bridge.categoryModel, row, "name")
        for row in range(bridge.categoryModel.rowCount())
    }
    assert {"全部工件", "未分类"}.issubset(category_names)

    names = {_role_value(bridge.workpieceModel, row, "name") for row in range(bridge.workpieceModel.rowCount())}
    assert names == {"part_a", "cloud_a"}

    for row in range(bridge.workpieceModel.rowCount()):
        if _role_value(bridge.workpieceModel, row, "name") == "part_a":
            bridge.selectWorkpiece(row)
            break
    assert bridge.selectedName == "part_a"
    assert bridge.selectedWeldSidecarName == "part_a.welds.json"
    assert bridge.selectedWeldCount == 1
    assert bridge.selectedVisibleIndex >= 0

    bridge.setSearchQuery("cloud")
    assert bridge.workpieceModel.rowCount() == 1
    assert _role_value(bridge.workpieceModel, 0, "name") == "cloud_a"
    assert bridge.selectedName == "cloud_a"
    assert bridge.selectedVisibleIndex == 0

    bridge.setSearchQuery("")
    bridge.setCategoryFilter("未分类", "", 0)
    assert bridge.visibleCount == 2


def test_workpiece_bridge_renames_and_deletes_selected(tmp_path) -> None:
    _app()
    (tmp_path / "part_a.stl").write_text("solid part_a\nendsolid part_a\n", encoding="utf-8")
    (tmp_path / "part_a.welds.json").write_text(
        '{"unit":"mm","welds":[{"weld_id":"W001","polyline_points_cad":[[0,0,0],[1,0,0]]}]}',
        encoding="utf-8",
    )

    bridge = WorkpieceBridge(tmp_path)

    assert bridge.selectedName == "part_a"
    assert bridge.renameSelected("part_b") is True
    assert bridge.selectedName == "part_b"
    assert (tmp_path / "part_b.stl").is_file()
    assert (tmp_path / "part_b.welds.json").is_file()
    assert bridge.deleteSelected() is True
    assert bridge.workpieceModel.rowCount() == 0
    assert not (tmp_path / "part_b.stl").exists()
    assert not (tmp_path / "part_b.welds.json").exists()


def test_device_bridge_exposes_p5_models() -> None:
    _app()
    bridge = DeviceBridge()

    assert bridge.deviceSummaryModel.rowCount() == 4
    assert _role_value(bridge.deviceSummaryModel, 0, "value") == "未连接"

    bridge.updateDeviceState(True, True, True, False)
    assert _role_value(bridge.deviceSummaryModel, 0, "value") == "已连接"
    assert _role_value(bridge.deviceSummaryModel, 3, "value") == "已连接"

    assert bridge.globalParamModel.rowCount() == 8
    bridge.setGlobalParamValue("weld_speed", "9.5")
    values = {
        _role_value(bridge.globalParamModel, row, "key"): _role_value(bridge.globalParamModel, row, "value")
        for row in range(bridge.globalParamModel.rowCount())
    }
    assert values["weld_speed"] == "9.5"

    bridge.resetGlobalParams()
    values = {
        _role_value(bridge.globalParamModel, row, "key"): _role_value(bridge.globalParamModel, row, "value")
        for row in range(bridge.globalParamModel.rowCount())
    }
    assert values["weld_speed"] == "8.0"

    assert bridge.reportBarModel.rowCount() == 2
    assert bridge.reportStatsModel.rowCount() >= 10
