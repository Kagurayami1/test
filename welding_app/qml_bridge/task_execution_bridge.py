from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from welding_app.config import DEFAULT_SIM_MODEL_KEY
from welding_app.domain.weld_task import WeldTask
from welding_app.qml_bridge._list_model import DictListModel
from welding_app.qml_bridge.log_model import LogModel

try:
    from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS
except Exception:
    AVAILABLE_MODELS = {
        DEFAULT_SIM_MODEL_KEY: {
            "name": "JAKA A5",
            "joints": 6,
            "description": "默认仿真模型",
        }
    }


_DEFAULT_TASKS = [
    WeldTask("W001", True, "执行中", "WPS-001"),
    WeldTask("W002", False, "待执行", "WPS-001"),
    WeldTask("W003", False, "待执行", "WPS-002"),
    WeldTask("W004", True, "已完成", "WPS-002"),
    WeldTask("W005", True, "已完成", "WPS-003"),
    WeldTask("W006", False, "异常", "WPS-004"),
    WeldTask("W007", False, "待执行", "WPS-005"),
    WeldTask("W008", False, "待执行", "WPS-005"),
]


class TaskExecutionBridge(QObject):
    """Task workbench actions and list models for QML."""

    taskSummaryChanged = Signal()
    actionRequested = Signal(str, object)

    def __init__(self, log_model: LogModel | None = None) -> None:
        super().__init__()
        self._log_model = log_model
        self._selected_row = 0
        self._current_workpiece = "WELD-CELL-09"
        self._current_seam_group = "焊缝组A1"
        self._selected_model_key = DEFAULT_SIM_MODEL_KEY
        self.weldTaskModel = DictListModel(
            ("selected", "seamId", "processNo", "processOrType", "executionStatus", "active"),
            [self._task_to_row(task, row == 0) for row, task in enumerate(_DEFAULT_TASKS)],
        )
        self.simulationModel = DictListModel(
            ("key", "name", "joints", "description", "selected"),
            [self._model_to_row(key, config) for key, config in AVAILABLE_MODELS.items()],
        )
        self.processOptions = DictListModel(
            ("value",),
            [{"value": value} for value in ("WPS-001", "WPS-002", "WPS-003", "WPS-004", "WPS-005")],
        )

    def _task_to_row(self, task: WeldTask, active: bool = False) -> dict[str, object]:
        return {
            "selected": task.selected,
            "seamId": task.seam_id,
            "processNo": task.process_no,
            "processOrType": task.process_no,
            "executionStatus": task.status,
            "active": active,
        }

    def _model_to_row(self, key: str, config: dict[str, object]) -> dict[str, object]:
        return {
            "key": key,
            "name": str(config.get("name", key)),
            "joints": int(config.get("joints", 0)),
            "description": str(config.get("description", "")),
            "selected": key == self._selected_model_key,
        }

    @Property(str, notify=taskSummaryChanged)
    def currentWorkpiece(self) -> str:
        return self._current_workpiece

    @Property(str, notify=taskSummaryChanged)
    def currentSeamGroup(self) -> str:
        return self._current_seam_group

    @Property(str, notify=taskSummaryChanged)
    def selectedModelKey(self) -> str:
        return self._selected_model_key

    @Property(str, notify=taskSummaryChanged)
    def taskProgressSummary(self) -> str:
        completed = self._completed_count()
        total = self.weldTaskModel.rowCount()
        return f"已完成: {completed} / {total}"

    @Property(str, notify=taskSummaryChanged)
    def taskProgressPercentText(self) -> str:
        return f"任务进度: {self._progress_percent()}%"

    @Property(int, notify=taskSummaryChanged)
    def taskProgressPercent(self) -> int:
        return self._progress_percent()

    @Property(str, notify=taskSummaryChanged)
    def selectedSummary(self) -> str:
        selected = sum(1 for row in self.weldTaskModel.rows() if bool(row.get("selected")))
        total = self.weldTaskModel.rowCount()
        return f"已选择: {selected} / {total}"

    @Property(str, notify=taskSummaryChanged)
    def selectedProgressPercentText(self) -> str:
        return f"任务进度: {self._selected_percent()}%"

    @Property(int, notify=taskSummaryChanged)
    def selectedProgressPercent(self) -> int:
        return self._selected_percent()

    @Slot(int)
    def selectTask(self, row: int) -> None:
        if not 0 <= row < self.weldTaskModel.rowCount():
            return
        for idx in range(self.weldTaskModel.rowCount()):
            self.weldTaskModel.update_row(idx, {"active": idx == row})
        self._selected_row = row
        item = self.weldTaskModel.row_at(row)
        if item is not None:
            self.actionRequested.emit("taskSelected", item)
        self.taskSummaryChanged.emit()

    @Slot(int, bool)
    def setTaskSelected(self, row: int, selected: bool) -> None:
        if self.weldTaskModel.update_row(row, {"selected": selected}):
            self.taskSummaryChanged.emit()

    @Slot(bool)
    def selectAllTasks(self, selected: bool) -> None:
        for row in range(self.weldTaskModel.rowCount()):
            self.weldTaskModel.update_row(row, {"selected": selected})
        self._append_log("INFO", "已全选任务" if selected else "已取消全选任务")
        self.taskSummaryChanged.emit()

    @Slot(str)
    def selectSimulationModel(self, model_key: str) -> None:
        if model_key not in AVAILABLE_MODELS:
            self._append_log("WARN", f"未知仿真模型：{model_key}")
            return
        self._selected_model_key = model_key
        for row, item in enumerate(self.simulationModel.rows()):
            self.simulationModel.update_row(row, {"selected": item["key"] == model_key})
        self.taskSummaryChanged.emit()

    @Slot()
    def loadSimulationModelAction(self) -> None:
        self.actionRequested.emit("loadSimulationModel", {"modelKey": self._selected_model_key})
        self._append_log("INFO", f"请求加载机器人模型：{self._selected_model_key}")

    @Slot(str)
    def requestAction(self, action: str) -> None:
        self.actionRequested.emit(action, {})
        messages = {
            "capturePointCloud": "请求拍照保存点云",
            "openCaptureResult": "请求查看采集结果",
            "clearSimulationOverlay": "请求清除叠加结果",
            "resetSimulation": "请求复位仿真",
            "startTask": "请求开始任务",
            "pauseTask": "请求暂停任务",
            "resumeTask": "请求继续任务",
            "stopTask": "请求停止任务",
            "simulate": "请求仿真运行",
        }
        self._append_log("INFO", messages.get(action, f"请求动作：{action}"))

    def _completed_count(self) -> int:
        return sum(1 for row in self.weldTaskModel.rows() if row.get("executionStatus") == "已完成")

    def _progress_percent(self) -> int:
        total = self.weldTaskModel.rowCount()
        return int(self._completed_count() / max(1, total) * 100)

    def _selected_percent(self) -> int:
        total = self.weldTaskModel.rowCount()
        selected = sum(1 for row in self.weldTaskModel.rows() if bool(row.get("selected")))
        return int(selected / max(1, total) * 100)

    def _append_log(self, level: str, message: str) -> None:
        if self._log_model is not None:
            self._log_model.append(level, message)
