import sys
import os
from pathlib import Path

# Ensure the root directory is in sys.path so welding_app can be imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from welding_app.qt_runtime import configure_qt_runtime_paths

configure_qt_runtime_paths()

from PySide6.QtCore import QTimer, Qt, QUrl
from PySide6.QtGui import QColor, QSurfaceFormat
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QApplication, QWidget

from welding_app.config import APP_NAME
from welding_app.hybrid_viewport import HybridViewportCoordinator
from welding_app.qml_bridge import (
    AppBridge,
    DeviceBridge,
    LogModel,
    SimulationBridge,
    TaskExecutionBridge,
    TelemetryBridge,
    WorkpieceBridge,
)


def configure_qt_graphics_backend() -> None:
    """Use one OpenGL backend for QML and the embedded MuJoCo QOpenGLWidget."""
    os.environ.setdefault("QSG_RHI_BACKEND", "opengl")
    os.environ.setdefault("QSG_RENDER_LOOP", "basic")
    if QApplication.instance() is None:
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL, True)
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)


class QmlHybridWindow(QWidget):
    """QML shell with a masked opening for the existing QWidget MuJoCo viewport."""

    def __init__(self) -> None:
        configure_qt_graphics_backend()
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setMinimumSize(1180, 720)
        self.resize(1280, 720)
        self.setStyleSheet("background: #06111b;")

        self.log_model = LogModel()
        self.app_bridge = AppBridge()
        self.task_execution_bridge = TaskExecutionBridge(self.log_model)
        self.telemetry_bridge = TelemetryBridge()
        self.workpiece_bridge = WorkpieceBridge()
        self.device_bridge = DeviceBridge()
        self.simulation_bridge = SimulationBridge(self.log_model)

        from welding_app.views.simulation_view import SimulationView

        self.sim_view = SimulationView()
        self.sim_view.setParent(self)
        self.sim_view.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.sim_view.hide()
        self.simulation_bridge.attach_view(self.sim_view)

        self.quick = QQuickWidget(self)
        self.quick.setGeometry(self.rect())
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        # The viewport portion of this widget is transparent. Registered QML
        # overlays are composited above the sibling OpenGL widget by the
        # HybridViewportCoordinator.
        self.quick.setClearColor(QColor(0, 0, 0, 0))
        self.quick.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)

        self._install_context(self.quick.engine())
        qml_dir = Path(__file__).parent / "qml"
        self.quick.engine().addImportPath(str(qml_dir))
        self.quick.setSource(QUrl.fromLocalFile(str(qml_dir / "AppContent.qml")))

        if self.quick.status() == QQuickWidget.Status.Error:
            for error in self.quick.errors():
                print(error.toString(), file=sys.stderr)

        self.app_bridge.windowActionRequested.connect(self._handle_window_action)
        self.viewport_coordinator = HybridViewportCoordinator(
            quick=self.quick,
            simulation_view=self.sim_view,
            is_viewport_active=lambda: self.app_bridge.currentPage == "task-exec",
        )
        self.app_bridge.currentPageChanged.connect(self._schedule_viewport_sync)
        self.app_bridge.overlayGeometryChanged.connect(self._schedule_viewport_sync)
        self._viewport_sync_pending = False
        self._schedule_viewport_sync()

        QTimer.singleShot(150, lambda: self.simulation_bridge.loadModel(self.task_execution_bridge.selectedModelKey))

    def _install_context(self, engine) -> None:
        context = engine.rootContext()
        context.setContextProperty("appBridge", self.app_bridge)
        context.setContextProperty("taskExecutionBridge", self.task_execution_bridge)
        context.setContextProperty("weldTaskModel", self.task_execution_bridge.weldTaskModel)
        context.setContextProperty("simulationModel", self.task_execution_bridge.simulationModel)
        context.setContextProperty("processOptions", self.task_execution_bridge.processOptions)
        context.setContextProperty("telemetryBridge", self.telemetry_bridge)
        context.setContextProperty("logModel", self.log_model)
        context.setContextProperty("workpieceBridge", self.workpiece_bridge)
        context.setContextProperty("workpieceModel", self.workpiece_bridge.workpieceModel)
        context.setContextProperty("workpieceCategoryModel", self.workpiece_bridge.categoryModel)
        context.setContextProperty("deviceBridge", self.device_bridge)
        context.setContextProperty("deviceSummaryModel", self.device_bridge.deviceSummaryModel)
        context.setContextProperty("deviceActionModel", self.device_bridge.deviceActionModel)
        context.setContextProperty("globalParamModel", self.device_bridge.globalParamModel)
        context.setContextProperty("reportBarModel", self.device_bridge.reportBarModel)
        context.setContextProperty("reportStatsModel", self.device_bridge.reportStatsModel)
        context.setContextProperty("simulationBridge", self.simulation_bridge)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        quick = getattr(self, "quick", None)
        if quick is None:
            return
        quick.setGeometry(self.rect())
        self._schedule_viewport_sync()

    def _handle_window_action(self, action: str) -> None:
        if action == "minimize":
            self.showMinimized()
        elif action == "maximize":
            if self.isMaximized():
                self.showNormal()
            else:
                self.showMaximized()
        elif action == "close":
            self.close()

    def _sync_simulation_view_geometry(self) -> None:
        self._viewport_sync_pending = False
        self.viewport_coordinator.sync()

    def _schedule_viewport_sync(self) -> None:
        """Coalesce QML layout changes into one post-layout synchronization."""
        if self._viewport_sync_pending:
            return
        self._viewport_sync_pending = True
        QTimer.singleShot(0, self._sync_simulation_view_geometry)


def main():
    configure_qt_graphics_backend()
    fmt = QSurfaceFormat()
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    window = QmlHybridWindow()
    window.show()
    sys.exit(app.exec())


def _legacy_qml_engine_main():
    """Keep the old pure-QML engine available for lightweight smoke checks."""
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine

    configure_qt_graphics_backend()
    app = QGuiApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    engine = QQmlApplicationEngine()
    log_model = LogModel()
    app_bridge = AppBridge()
    task_execution_bridge = TaskExecutionBridge(log_model)
    telemetry_bridge = TelemetryBridge()
    workpiece_bridge = WorkpieceBridge()
    device_bridge = DeviceBridge()
    simulation_bridge = SimulationBridge(log_model)

    context = engine.rootContext()
    context.setContextProperty("appBridge", app_bridge)
    context.setContextProperty("taskExecutionBridge", task_execution_bridge)
    context.setContextProperty("weldTaskModel", task_execution_bridge.weldTaskModel)
    context.setContextProperty("simulationModel", task_execution_bridge.simulationModel)
    context.setContextProperty("processOptions", task_execution_bridge.processOptions)
    context.setContextProperty("telemetryBridge", telemetry_bridge)
    context.setContextProperty("logModel", log_model)
    context.setContextProperty("workpieceBridge", workpiece_bridge)
    context.setContextProperty("workpieceModel", workpiece_bridge.workpieceModel)
    context.setContextProperty("workpieceCategoryModel", workpiece_bridge.categoryModel)
    context.setContextProperty("deviceBridge", device_bridge)
    context.setContextProperty("deviceSummaryModel", device_bridge.deviceSummaryModel)
    context.setContextProperty("deviceActionModel", device_bridge.deviceActionModel)
    context.setContextProperty("globalParamModel", device_bridge.globalParamModel)
    context.setContextProperty("reportBarModel", device_bridge.reportBarModel)
    context.setContextProperty("reportStatsModel", device_bridge.reportStatsModel)
    context.setContextProperty("simulationBridge", simulation_bridge)
    
    qml_dir = Path(__file__).parent / "qml"
    
    # Add qml_dir to import path for components
    engine.addImportPath(str(qml_dir))
    
    main_qml = qml_dir / "App.qml"
    
    engine.load(QUrl.fromLocalFile(str(main_qml)))
    
    if not engine.rootObjects():
        sys.exit(-1)
        
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
