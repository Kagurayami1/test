import sys
import os
from pathlib import Path

# Ensure the root directory is in sys.path so welding_app can be imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _configure_qt_runtime_paths() -> None:
    """Make venvs that inherit conda PySide6 able to find Qt DLLs and QML plugins."""
    base = Path(sys.base_prefix)
    qt_root = base / "Library" / "lib" / "qt6"
    qt_bin = base / "Library" / "bin"
    qt_plugin = qt_root / "plugins"
    qt_qml = qt_root / "qml"

    for dll_dir in (qt_bin, qt_root / "bin"):
        if dll_dir.is_dir():
            os.environ["PATH"] = f"{dll_dir}{os.pathsep}{os.environ.get('PATH', '')}"
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(str(dll_dir))

    if qt_plugin.is_dir():
        os.environ.setdefault("QT_PLUGIN_PATH", str(qt_plugin))
    if qt_qml.is_dir():
        os.environ.setdefault("QML2_IMPORT_PATH", str(qt_qml))


_configure_qt_runtime_paths()

from PySide6.QtCore import QObject, QPointF, QPoint, QRect, QTimer, Qt, QUrl
from PySide6.QtGui import QColor, QRegion, QSurfaceFormat
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QApplication, QWidget

from welding_app.config import APP_NAME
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


def viewport_overlay_rects(
    view_rect: QRect,
    bounds: QRect,
    extra_overlay_rects: list[QRect] | None = None,
) -> list[QRect]:
    """QML overlays that remain visible above the live 3D viewport."""
    margin = 15

    def clipped(rect: QRect) -> QRect:
        return rect.intersected(bounds)

    rects: list[QRect] = []
    overlay_width = min(210, max(180, view_rect.width() - margin * 2))
    rects.append(
        clipped(QRect(view_rect.left() + margin, view_rect.top() + margin, overlay_width, 180))
    )

    playback_width = min(330, max(220, view_rect.width() - margin * 2))
    rects.append(
        clipped(
            QRect(
                view_rect.left() + max(margin, (view_rect.width() - playback_width) // 2),
                view_rect.top() + margin,
                playback_width,
                100,
            )
        )
    )

    rects.append(
        clipped(QRect(view_rect.right() - margin - 60, view_rect.top() + margin, 60, 60))
    )

    tcp_width = min(330, max(260, view_rect.width() - margin * 2))
    rects.append(
        clipped(
            QRect(
                view_rect.right() - margin - tcp_width,
                view_rect.bottom() - margin - 68,
                tcp_width,
                68,
            )
        )
    )
    for rect in extra_overlay_rects or []:
        rects.append(clipped(QRect(rect)))
    return [rect for rect in rects if rect.isValid() and not rect.isEmpty()]


def build_simulation_view_mask(
    view_rect: QRect,
    bounds: QRect,
    extra_overlay_rects: list[QRect] | None = None,
) -> QRegion:
    """Show the live GL viewport while cutting small holes for QML overlays."""
    local_bounds = QRect(0, 0, view_rect.width(), view_rect.height())
    region = QRegion(local_bounds)
    for rect in viewport_overlay_rects(view_rect, bounds, extra_overlay_rects):
        local_rect = QRect(rect)
        local_rect.translate(-view_rect.left(), -view_rect.top())
        region = region.subtracted(QRegion(local_rect.intersected(local_bounds)))
    return region


class HybridViewportCoordinator:
    """Synchronize the QML placeholder with the live QWidget/OpenGL simulation view."""

    def __init__(
        self,
        *,
        window: QWidget,
        quick: QQuickWidget,
        simulation_view: QWidget,
        app_bridge: AppBridge,
    ) -> None:
        self._window = window
        self._quick = quick
        self._simulation_view = simulation_view
        self._app_bridge = app_bridge
        self._last_view_rect = QRect()
        self._attached = False

    def sync(self) -> None:
        rect = self._resolve_viewport_rect()
        if rect is None:
            self.detach()
            return

        self._attached = True
        self._last_view_rect = rect
        self._simulation_view.setGeometry(rect)
        self._simulation_view.show()
        if hasattr(self._simulation_view, "set_viewport_rendering_enabled"):
            self._simulation_view.set_viewport_rendering_enabled(True)
        self._quick.clearMask()
        self._apply_simulation_mask(rect)
        self._quick.lower()
        self._simulation_view.raise_()

    def detach(self) -> None:
        if hasattr(self._simulation_view, "set_viewport_rendering_enabled"):
            self._simulation_view.set_viewport_rendering_enabled(False)
        self._simulation_view.hide()
        self._quick.clearMask()
        self._simulation_view.clearMask()
        gl_widget = getattr(self._simulation_view, "gl_widget", None)
        if gl_widget is not None:
            gl_widget.clearMask()
        self._last_view_rect = QRect()
        self._attached = False

    def _apply_simulation_mask(self, view_rect: QRect) -> None:
        mask = build_simulation_view_mask(view_rect, self._quick.rect(), self._qml_overlay_rects())
        self._simulation_view.setMask(mask)
        gl_widget = getattr(self._simulation_view, "gl_widget", None)
        if gl_widget is not None:
            gl_widget.setMask(mask.translated(QPoint(0, 0)))

    @property
    def attached(self) -> bool:
        return self._attached

    @property
    def last_view_rect(self) -> QRect:
        return QRect(self._last_view_rect)

    def _resolve_viewport_rect(self) -> QRect | None:
        root = self._quick.rootObject()
        if root is None or self._app_bridge.currentPage != "task-exec":
            return None

        host = root.findChild(QObject, "simulationViewportHost")
        if host is None:
            return None

        width = int(float(host.property("width") or 0))
        height = int(float(host.property("height") or 0))
        if width <= 2 or height <= 2:
            return None

        try:
            point = host.mapToItem(root, QPointF(0, 0))
        except Exception:
            return None

        rect = QRect(int(point.x()), int(point.y()), width, height)
        rect = rect.intersected(self._quick.rect())
        if rect.width() <= 2 or rect.height() <= 2:
            return None
        return rect

    def _qml_overlay_rects(self) -> list[QRect]:
        root = self._quick.rootObject()
        if root is None:
            return []

        toolbar = root.findChild(QObject, "mainToolbar")
        if toolbar is None or not bool(toolbar.property("globalParamsMenuOpen")):
            return []

        try:
            x = float(toolbar.property("globalParamsMenuX") or 0)
            y = float(toolbar.property("globalParamsMenuY") or 0)
            width = int(float(toolbar.property("globalParamsMenuWidth") or 0))
            height = int(float(toolbar.property("globalParamsMenuHeight") or 0))
            point = toolbar.mapToItem(root, QPointF(x, y))
        except Exception:
            return []

        if width <= 0 or height <= 0:
            return []
        return [QRect(int(point.x()) - 2, int(point.y()) - 2, width + 4, height + 4)]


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
        self.quick.setClearColor(QColor("#06111b"))

        self._install_context(self.quick.engine())
        qml_dir = Path(__file__).parent / "qml"
        self.quick.engine().addImportPath(str(qml_dir))
        self.quick.setSource(QUrl.fromLocalFile(str(qml_dir / "AppContent.qml")))

        if self.quick.status() == QQuickWidget.Status.Error:
            for error in self.quick.errors():
                print(error.toString(), file=sys.stderr)

        self.app_bridge.windowActionRequested.connect(self._handle_window_action)
        self.viewport_coordinator = HybridViewportCoordinator(
            window=self,
            quick=self.quick,
            simulation_view=self.sim_view,
            app_bridge=self.app_bridge,
        )
        self.app_bridge.currentPageChanged.connect(self._sync_simulation_view_geometry)
        self.app_bridge.overlayGeometryChanged.connect(self._sync_simulation_view_geometry)
        self.quick.lower()

        self._geometry_timer = QTimer(self)
        self._geometry_timer.setInterval(80)
        self._geometry_timer.timeout.connect(self._sync_simulation_view_geometry)
        self._geometry_timer.start()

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
        self.quick.setGeometry(self.rect())
        self._sync_simulation_view_geometry()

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
        self.viewport_coordinator.sync()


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
