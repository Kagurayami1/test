from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem


class WeldingTaskTree(QTreeWidget):
    taskSelected = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setHeaderLabels(["焊接任务"])
        self.setAlternatingRowColors(False)
        self.itemClicked.connect(self._on_item_clicked)
        self._build_tree()
        self.expandAll()

    def _build_tree(self) -> None:
        project = QTreeWidgetItem(["项目：机器人焊接单元"])
        setup = QTreeWidgetItem(["工站配置"])
        setup.addChildren([
            QTreeWidgetItem(["机器人模型"]),
            QTreeWidgetItem(["工具坐标系 TCP"]),
            QTreeWidgetItem(["工件与夹具"]),
            QTreeWidgetItem(["安全区域"]),
        ])

        process = QTreeWidgetItem(["焊接工艺"])
        process.addChildren([
            QTreeWidgetItem(["焊缝列表"]),
            QTreeWidgetItem(["焊接参数"]),
            QTreeWidgetItem(["摆焊设置"]),
            QTreeWidgetItem(["起弧/收弧"]),
        ])

        planning = QTreeWidgetItem(["轨迹规划"])
        planning.addChildren([
            QTreeWidgetItem(["路径点示教"]),
            QTreeWidgetItem(["碰撞检测"]),
            QTreeWidgetItem(["轨迹仿真"]),
            QTreeWidgetItem(["程序导出"]),
        ])

        monitor = QTreeWidgetItem(["运行监控"])
        monitor.addChildren([
            QTreeWidgetItem(["机器人状态"]),
            QTreeWidgetItem(["焊机状态"]),
            QTreeWidgetItem(["报警记录"]),
        ])

        project.addChildren([setup, process, planning, monitor])
        self.addTopLevelItem(project)

    def _on_item_clicked(self, item: QTreeWidgetItem) -> None:
        self.taskSelected.emit(item.text(0))
