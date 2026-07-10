from __future__ import annotations

from PySide6.QtCore import QObject, QCoreApplication, QUrl, Signal

from welding_app.io.stl_catalog import scan_stl_directory
from welding_app.qml_bridge import (
    AppBridge,
    DeviceBridge,
    LogModel,
    SimulationBridge,
    TaskExecutionBridge,
    WorkpieceBridge,
)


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


def test_workpiece_selection_updates_rows_without_resetting_model(tmp_path) -> None:
    _app()
    for name in ("part_a", "part_b", "part_c"):
        (tmp_path / f"{name}.stl").write_text(f"solid {name}\nendsolid {name}\n", encoding="utf-8")

    bridge = WorkpieceBridge(tmp_path)
    model_resets: list[bool] = []
    catalog_events: list[bool] = []
    selection_events: list[bool] = []
    changed_rows: list[int] = []
    bridge.workpieceModel.modelAboutToBeReset.connect(lambda: model_resets.append(True))
    bridge.workpieceModel.dataChanged.connect(
        lambda top_left, _bottom_right, _roles: changed_rows.append(top_left.row())
    )
    bridge.catalogChanged.connect(lambda: catalog_events.append(True))
    bridge.selectionChanged.connect(lambda: selection_events.append(True))

    target_row = next(
        row
        for row in range(bridge.workpieceModel.rowCount())
        if _role_value(bridge.workpieceModel, row, "name") != bridge.selectedName
    )
    target_name = _role_value(bridge.workpieceModel, target_row, "name")
    bridge.selectWorkpiece(target_row)

    assert bridge.selectedName == target_name
    assert model_resets == []
    assert catalog_events == []
    assert selection_events == [True]
    assert target_row in changed_rows
    assert [
        _role_value(bridge.workpieceModel, row, "selected")
        for row in range(bridge.workpieceModel.rowCount())
    ].count(True) == 1


def test_workpiece_bridge_exposes_cached_thumbnail_source(tmp_path) -> None:
    _app()
    stl_path = tmp_path / "part_a.stl"
    thumb_root = tmp_path / "thumbs"
    stl_path.write_text("solid part_a\nendsolid part_a\n", encoding="utf-8")
    entry = scan_stl_directory(tmp_path)[0]
    thumb_path = entry.thumb_cache_path(thumb_root)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    thumb_path.write_bytes(b"cached-thumbnail")

    bridge = WorkpieceBridge(tmp_path, thumbnail_cache_root=thumb_root)

    assert bridge.workpieceModel.rowCount() == 1
    source = _role_value(bridge.workpieceModel, 0, "thumbnailSource")
    assert source.startswith("file:///")
    assert source.endswith(".png")
    assert _role_value(bridge.workpieceModel, 0, "thumbnailState") == "ready"
    assert bridge.selectedThumbnailSource == source
    assert bridge.selectedKind == "STL"


def test_thumbnail_refresh_does_not_reemit_selection_changed(tmp_path) -> None:
    _app()
    stl_path = tmp_path / "part_a.stl"
    thumb_root = tmp_path / "thumbs"
    stl_path.write_text("solid part_a\nendsolid part_a\n", encoding="utf-8")
    entry = scan_stl_directory(tmp_path)[0]
    thumb_path = entry.thumb_cache_path(thumb_root)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    thumb_path.write_bytes(b"cached-thumbnail")
    bridge = WorkpieceBridge(tmp_path, thumbnail_cache_root=thumb_root)
    selection_events: list[bool] = []
    thumbnail_events: list[bool] = []
    bridge.selectionChanged.connect(lambda: selection_events.append(True))
    bridge.selectedThumbnailChanged.connect(lambda: thumbnail_events.append(True))

    bridge.requestSelectedThumbnail()

    assert selection_events == []
    assert thumbnail_events == [True]


def test_workpiece_bridge_imports_external_stl_and_pcd_url(tmp_path) -> None:
    _app()
    catalog_root = tmp_path / "catalog"
    source_root = tmp_path / "source"
    source_root.mkdir()
    stl_source = source_root / "external_part.stl"
    pcd_source = source_root / "external_cloud.pcd"
    stl_source.write_text("solid external_part\nendsolid external_part\n", encoding="utf-8")
    pcd_source.write_text("# .PCD v0.7\nDATA ascii\n", encoding="utf-8")

    bridge = WorkpieceBridge(catalog_root)

    assert bridge.importWorkpiece(str(stl_source)) is True
    assert (catalog_root / "external_part.stl").is_file()
    assert bridge.selectedName == "external_part"

    assert bridge.importWorkpiece(QUrl.fromLocalFile(str(pcd_source)).toString()) is True
    assert (catalog_root / "external_cloud.pcd").is_file()
    assert bridge.selectedName == "external_cloud"
    assert {
        _role_value(bridge.workpieceModel, row, "kind")
        for row in range(bridge.workpieceModel.rowCount())
    } == {"STL", "PCD"}


def test_workpiece_bridge_renames_and_deletes_selected(tmp_path) -> None:
    _app()
    (tmp_path / "part_a.stl").write_text("solid part_a\nendsolid part_a\n", encoding="utf-8")
    (tmp_path / "part_a.welds.json").write_text(
        '{"unit":"mm","welds":[{"weld_id":"W001","polyline_points_cad":[[0,0,0],[1,0,0]]}]}',
        encoding="utf-8",
    )
    thumb_root = tmp_path / "thumbs"
    old_entry = scan_stl_directory(tmp_path)[0]
    old_thumb = old_entry.thumb_cache_path(thumb_root)
    old_thumb.parent.mkdir(parents=True, exist_ok=True)
    old_thumb.write_bytes(b"cached-thumbnail")

    bridge = WorkpieceBridge(tmp_path, thumbnail_cache_root=thumb_root)

    assert bridge.selectedName == "part_a"
    assert bridge.selectedThumbnailSource.endswith(old_thumb.name)
    assert bridge.renameSelected("part_b") is True
    assert bridge.selectedName == "part_b"
    assert (tmp_path / "part_b.stl").is_file()
    assert (tmp_path / "part_b.welds.json").is_file()
    new_entry = scan_stl_directory(tmp_path)[0]
    new_thumb = new_entry.thumb_cache_path(thumb_root)
    assert not old_thumb.exists()
    assert new_thumb.read_bytes() == b"cached-thumbnail"
    assert bridge.selectedThumbnailSource.endswith(new_thumb.name)
    assert bridge.deleteSelected() is True
    assert bridge.workpieceModel.rowCount() == 0
    assert not (tmp_path / "part_b.stl").exists()
    assert not (tmp_path / "part_b.welds.json").exists()
    assert not new_thumb.exists()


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


class _FakeSimulationView(QObject):
    logMessage = Signal(str, str)
    modelLoaded = Signal(str)
    realRobotMirrorDisabledForSimTest = Signal()
    realRobotTcpMirrorDisabledForSimTest = Signal()
    simulationPauseStateChanged = Signal(bool)
    cameraOrientationChanged = Signal(float, float)

    def __init__(self) -> None:
        super().__init__()
        self.loaded_models: list[str] = []
        self.reset_count = 0
        self.paused_states: list[bool] = []
        self.joint_targets: list[tuple[float, ...]] = []
        self.preview_count = 0
        self.joint_mirror_states: list[bool] = []
        self.tcp_mirror_states: list[bool] = []

    def load_model(self, model_key: str) -> bool:
        self.loaded_models.append(model_key)
        self.modelLoaded.emit(model_key)
        return True

    def reset_simulation(self) -> None:
        self.reset_count += 1

    def set_paused(self, paused: bool) -> None:
        self.paused_states.append(paused)
        self.simulationPauseStateChanged.emit(paused)

    def apply_simulation_joint_targets_degrees(self, degrees: object) -> None:
        self.joint_targets.append(tuple(float(value) for value in degrees))

    def run_weld_preview(self) -> None:
        self.preview_count += 1

    def set_real_robot_joint_mirror_enabled(self, enabled: bool) -> None:
        self.joint_mirror_states.append(enabled)

    def set_real_robot_tcp_mirror_enabled(self, enabled: bool) -> None:
        self.tcp_mirror_states.append(enabled)


def test_simulation_bridge_routes_qml_actions_to_view() -> None:
    _app()
    logs = LogModel()
    bridge = SimulationBridge(logs)
    view = _FakeSimulationView()

    bridge.attach_view(view)
    assert bridge.viewportAttached is True

    assert bridge.loadModel("jaka_A5_rvbust") is True
    assert view.loaded_models == ["jaka_A5_rvbust"]
    assert bridge.currentModelKey == "jaka_A5_rvbust"

    bridge.handleTaskAction("resetSimulation", {})
    assert view.reset_count == 1

    bridge.handleTaskAction("pauseTask", {})
    bridge.handleTaskAction("resumeTask", {})
    assert view.paused_states[-2:] == [True, False]

    for idx, value in enumerate((1, 2, 3, 4, 5, 6)):
        bridge.setJointValue(idx, float(value))
    bridge.handleTaskAction("simulateJointMove", {})
    assert view.joint_targets[-1] == (1.0, 2.0, 3.0, 4.0, 5.0, 6.0)

    bridge.handleTaskAction("simulate", {})
    assert view.preview_count == 1

    bridge.setTcpMirrorEnabled(True)
    bridge.setJointMirrorEnabled(True)
    assert view.tcp_mirror_states[-1] is False
    assert view.joint_mirror_states[-1] is True

    camera_events: list[bool] = []
    bridge.cameraOrientationChanged.connect(lambda: camera_events.append(True))
    view.cameraOrientationChanged.emit(215.0, -35.0)
    assert bridge.cameraAzimuth == 215.0
    assert bridge.cameraElevation == -35.0
    assert camera_events == [True]
