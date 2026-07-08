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

from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtCore import QUrl

from welding_app.config import APP_NAME
from welding_app.qml_bridge import (
    AppBridge,
    DeviceBridge,
    LogModel,
    TaskExecutionBridge,
    TelemetryBridge,
    WorkpieceBridge,
)

def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    
    engine = QQmlApplicationEngine()
    log_model = LogModel()
    app_bridge = AppBridge()
    task_execution_bridge = TaskExecutionBridge(log_model)
    telemetry_bridge = TelemetryBridge()
    workpiece_bridge = WorkpieceBridge()
    device_bridge = DeviceBridge()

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
