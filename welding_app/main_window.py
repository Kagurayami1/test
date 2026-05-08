from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QTabWidget,
    QToolBar,
    QWidget,
)

from welding_app.views.geometry_view import GeometryView
from welding_app.views.simulation_view import SimulationView
from welding_app.widgets.log_panel import LogPanel
from welding_app.widgets.parameter_panel import ParameterPanel
from welding_app.widgets.status_monitor import StatusMonitor
from welding_app.widgets.task_tree import WeldingTaskTree


class WeldingMainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("工业机器人焊接离线编程与仿真")
        self.setDockNestingEnabled(True)

        self.task_tree = WeldingTaskTree()
        self.sim_view = SimulationView()
        self.geometry_view = GeometryView()
        self.param_panel = ParameterPanel()
        self.log_panel = LogPanel()
        self.status_monitor = StatusMonitor()

        self._build_menu()
        self._build_toolbar()
        self._build_layout()
        self._connect_signals()

        self.statusBar().showMessage("就绪")
        self.log_panel.append_log("焊接软件主界面启动完成")
        self.log_panel.append_log("中心 3D 视图基于 03 MuJoCo/PySide6 可视化组件")

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("项目")
        new_action = QAction("新建焊接项目", self)
        new_action.triggered.connect(lambda: self._log("已创建空白焊接项目"))
        file_menu.addAction(new_action)

        load_action = QAction("加载默认机器人", self)
        load_action.triggered.connect(lambda: self.sim_view.load_model("ur5e"))
        file_menu.addAction(load_action)

        file_menu.addSeparator()
        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        view_menu = self.menuBar().addMenu("视图")
        view_menu.addAction("复位 3D 视图", lambda: self._log("3D 视图复位命令已预留"))
        view_menu.addAction("清空工程几何", self.geometry_view.clear_scene)

        import_menu = self.menuBar().addMenu("导入")
        import_menu.addAction("导入 Open3D/PCD 点云", self._load_point_cloud)
        import_menu.addAction("导入 STL 模型", self._load_stl_model)

        help_menu = self.menuBar().addMenu("帮助")
        help_menu.addAction("关于", self._show_about)

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("主工具栏")
        toolbar.setMovable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        load_robot = QAction("加载 UR5e", self)
        load_robot.triggered.connect(lambda: self.sim_view.load_model("ur5e"))
        toolbar.addAction(load_robot)

        reset = QAction("复位仿真", self)
        reset.triggered.connect(self.sim_view.reset_simulation)
        toolbar.addAction(reset)

        preview = QAction("焊接轨迹预览", self)
        preview.triggered.connect(self.sim_view.run_weld_preview)
        toolbar.addAction(preview)

        point_cloud = QAction("导入点云", self)
        point_cloud.triggered.connect(self._load_point_cloud)
        toolbar.addAction(point_cloud)

        stl = QAction("导入 STL", self)
        stl.triggered.connect(self._load_stl_model)
        toolbar.addAction(stl)

        tcp = QAction("显示 TCP 轨迹", self)
        tcp.triggered.connect(self._show_tcp_trajectory)
        toolbar.addAction(tcp)

    def _build_layout(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._wrap_panel("任务流程", self.task_tree))
        splitter.addWidget(self._build_center_workspace())
        splitter.addWidget(self._wrap_panel("参数设置", self.param_panel))
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([260, 860, 330])
        self.setCentralWidget(splitter)

        log_dock = QDockWidget("运行日志 / 状态监控", self)
        log_dock.setObjectName("LogDock")
        bottom_splitter = QSplitter(Qt.Orientation.Horizontal)
        bottom_splitter.addWidget(self.log_panel)
        bottom_splitter.addWidget(self.status_monitor)
        bottom_splitter.setStretchFactor(0, 1)
        bottom_splitter.setStretchFactor(1, 0)
        bottom_splitter.setSizes([980, 320])
        log_dock.setWidget(bottom_splitter)
        log_dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, log_dock)
        self.resizeDocks([log_dock], [210], Qt.Orientation.Vertical)

    def _wrap_panel(self, title: str, widget: QWidget) -> QWidget:
        container = QWidget()
        container.setObjectName("panelShell")
        from PySide6.QtWidgets import QVBoxLayout

        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setObjectName("panelTitle")
        layout.addWidget(label)
        layout.addWidget(widget)
        return container

    def _build_center_workspace(self) -> QWidget:
        workspace = QWidget()
        from PySide6.QtWidgets import QVBoxLayout

        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        hero = QFrame()
        hero.setObjectName("heroBar")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(14, 10, 14, 10)
        hero_layout.setSpacing(12)

        title_box = QWidget()
        title_layout = QVBoxLayout(title_box)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        title = QLabel("工业机器人焊接可视化工作站")
        title.setObjectName("heroTitle")
        subtitle = QLabel("机器人仿真 / 工件点云 / STL模型 / TCP轨迹")
        subtitle.setObjectName("heroSubTitle")
        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)
        hero_layout.addWidget(title_box, stretch=1)

        self.metric_robot = QLabel("机器人\n未加载")
        self.metric_robot.setObjectName("metricCard")
        self.metric_scene = QLabel("场景\n仿真就绪")
        self.metric_scene.setObjectName("metricCard")
        self.metric_path = QLabel("轨迹\n待生成")
        self.metric_path.setObjectName("metricCard")
        hero_layout.addWidget(self.metric_robot)
        hero_layout.addWidget(self.metric_scene)
        hero_layout.addWidget(self.metric_path)
        layout.addWidget(hero)

        self.center_tabs = QTabWidget()
        self.center_tabs.addTab(self.sim_view, "机器人仿真")
        self.center_tabs.addTab(self.geometry_view, "点云 / STL / TCP轨迹")
        layout.addWidget(self.center_tabs, stretch=1)
        return workspace

    def _connect_signals(self) -> None:
        self.task_tree.taskSelected.connect(lambda name: self._log(f"选中任务：{name}"))
        self.param_panel.loadRobotRequested.connect(self.sim_view.load_model)
        self.param_panel.resetRequested.connect(self.sim_view.reset_simulation)
        self.param_panel.pauseRequested.connect(self.sim_view.set_paused)
        self.param_panel.simulateRequested.connect(self.sim_view.run_weld_preview)
        self.sim_view.logMessage.connect(self.log_panel.append_log)
        self.geometry_view.logMessage.connect(self.log_panel.append_log)
        self.sim_view.modelLoaded.connect(self._on_model_loaded)

    def _on_model_loaded(self, model_key: str) -> None:
        self.param_panel.set_status(f"已加载 {model_key}")
        self.metric_robot.setText(f"机器人\n{model_key}")
        self.status_monitor.set_robot(model_key)
        self.statusBar().showMessage(f"已加载机器人模型：{model_key}")

    def _log(self, message: str) -> None:
        self.log_panel.append_log(message)
        self.statusBar().showMessage(message)

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "关于",
            "工业机器人焊接离线编程与仿真主界面\n"
            "内置 MuJoCo 机器人仿真、点云/STL 显示和 TCP 轨迹可视化。",
        )

    def _load_point_cloud(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入点云",
            "",
            "Point Cloud (*.pcd);;All Files (*.*)",
        )
        if not path:
            return
        self.center_tabs.setCurrentWidget(self.geometry_view)
        self.geometry_view.load_point_cloud(path)
        self.metric_scene.setText("场景\n点云已加载")
        self.status_monitor.set_program("点云检查")

    def _load_stl_model(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入 STL 模型",
            "",
            "STL Model (*.stl);;All Files (*.*)",
        )
        if not path:
            return
        self.center_tabs.setCurrentWidget(self.geometry_view)
        self.geometry_view.load_stl(path)
        self.metric_scene.setText("场景\nSTL已加载")
        self.status_monitor.set_program("模型检查")

    def _show_tcp_trajectory(self) -> None:
        points = self.sim_view.tcp_trajectory_points()
        self.center_tabs.setCurrentWidget(self.geometry_view)
        self.geometry_view.show_tcp_trajectory(points)
        self.metric_path.setText(f"轨迹\n{len(points)}点")
        self.status_monitor.set_program("轨迹预览")
        if len(points):
            p = points[-1]
            self.status_monitor.set_tcp_text(f"{p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f}")
