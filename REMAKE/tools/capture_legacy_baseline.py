"""Capture review baselines from the current legacy working tree.

The tool is intentionally outside the legacy repository.  It accepts the
legacy root at runtime and writes only to the requested output directory.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from pathlib import Path


PAGES = (
    "task-exec",
    "workpiece-mgr",
    "device-mgr",
    "global-params-welding",
    "report",
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Capture legacy UI baselines")
    parser.add_argument("--legacy-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--target",
        choices=("qml-pages", "hybrid-pages", "workpiece-preview", "path-planning", "registration", "all"),
        default="all",
    )
    return parser


def _wait(milliseconds: int = 250) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def _install_qml_context(engine: object) -> object:
    from welding_app.qml_bridge import (
        AppBridge,
        DeviceBridge,
        LogModel,
        SimulationBridge,
        TaskExecutionBridge,
        TelemetryBridge,
        WorkpieceBridge,
    )

    log_model = LogModel()
    app_bridge = AppBridge()
    task = TaskExecutionBridge(log_model)
    telemetry = TelemetryBridge()
    workpiece = WorkpieceBridge()
    device = DeviceBridge()
    simulation = SimulationBridge(log_model)
    context = engine.rootContext()
    context.setContextProperty("appBridge", app_bridge)
    context.setContextProperty("taskExecutionBridge", task)
    context.setContextProperty("weldTaskModel", task.weldTaskModel)
    context.setContextProperty("simulationModel", task.simulationModel)
    context.setContextProperty("processOptions", task.processOptions)
    context.setContextProperty("telemetryBridge", telemetry)
    context.setContextProperty("logModel", log_model)
    context.setContextProperty("workpieceBridge", workpiece)
    context.setContextProperty("workpieceModel", workpiece.workpieceModel)
    context.setContextProperty("workpieceCategoryModel", workpiece.categoryModel)
    context.setContextProperty("deviceBridge", device)
    context.setContextProperty("deviceSummaryModel", device.deviceSummaryModel)
    context.setContextProperty("deviceActionModel", device.deviceActionModel)
    context.setContextProperty("globalParamModel", device.globalParamModel)
    context.setContextProperty("reportBarModel", device.reportBarModel)
    context.setContextProperty("reportStatsModel", device.reportStatsModel)
    context.setContextProperty("simulationBridge", simulation)
    # Keep all context objects alive for the engine lifetime.
    engine._baseline_context_objects = (  # type: ignore[attr-defined]
        log_model,
        app_bridge,
        task,
        telemetry,
        workpiece,
        device,
        simulation,
    )
    return app_bridge


def _capture_qml_pages(legacy_root: Path, output_dir: Path) -> list[str]:
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlApplicationEngine

    qml_dir = legacy_root / "welding_app" / "qml"
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(qml_dir))
    app_bridge = _install_qml_context(engine)
    engine.load(QUrl.fromLocalFile(str(qml_dir / "App.qml")))
    roots = engine.rootObjects()
    if not roots:
        raise RuntimeError("legacy App.qml did not create a root window")
    window = roots[0]
    window.setWidth(1440)
    window.setHeight(900)
    window.show()
    _wait(600)

    captured: list[str] = []
    for index, page in enumerate(PAGES):
        app_bridge.switchPage(page)
        _wait(350)
        screen = window.screen()
        if screen is None:
            raise RuntimeError("legacy QML window has no screen")
        image = screen.grabWindow(window.winId())
        path = output_dir / f"legacy-page-{page}.png"
        if image.isNull() or not image.save(str(path)):
            raise RuntimeError(f"failed to capture {page}")
        captured.append(path.name)
        if index == 0:
            main_path = output_dir / "legacy-main-window.png"
            if image.save(str(main_path)):
                captured.append(main_path.name)
    window.close()
    _wait(50)
    return captured


def _capture_hybrid_pages(output_dir: Path) -> list[str]:
    from welding_app.qml_app import QmlHybridWindow

    window = QmlHybridWindow()
    window.resize(1440, 900)
    window.show()
    _wait(1800)
    captured: list[str] = []
    for page in PAGES:
        window.app_bridge.switchPage(page)
        _wait(450)
        screen = window.screen()
        if screen is None:
            raise RuntimeError("legacy hybrid window has no screen")
        image = screen.grabWindow(window.winId())
        path = output_dir / f"legacy-hybrid-page-{page}.png"
        if image.isNull() or not image.save(str(path)):
            raise RuntimeError(f"failed to capture hybrid page {page}")
        captured.append(path.name)
    window.close()
    _wait(150)
    return captured


def _capture_widget(widget: object, path: Path, width: int, height: int) -> str:
    widget.resize(width, height)
    widget.show()
    _wait(500)
    screen = widget.screen()
    image = screen.grabWindow(widget.winId()) if screen is not None else widget.grab()
    if image.isNull() or not image.save(str(path)):
        raise RuntimeError(f"failed to capture {path.name}")
    widget.close()
    _wait(50)
    return path.name


def _capture_workpiece_preview(legacy_root: Path, output_dir: Path) -> list[str]:
    from welding_app.io.stl_catalog import scan_stl_directory
    from welding_app.widgets.workpiece_geometry_preview_page import WorkpieceGeometryPreviewPage

    page = WorkpieceGeometryPreviewPage()
    entries = scan_stl_directory(legacy_root / "resources" / "stl")
    if entries:
        page.present(entries[0])
    page.resize(1280, 820)
    page.show()
    _wait(800)
    shell_path = output_dir / "legacy-workpiece-large-preview-shell.png"
    native_path = output_dir / "legacy-workpiece-large-preview.png"
    if not page.grab().save(str(shell_path)):
        raise RuntimeError("failed to capture workpiece preview shell")
    screen = page.screen()
    image = screen.grabWindow(page.winId()) if screen is not None else page.grab()
    if image.isNull() or not image.save(str(native_path)):
        raise RuntimeError("failed to capture native workpiece preview")
    page.close()
    _wait(50)
    page.shutdown()
    return [native_path.name, shell_path.name]


def _capture_moveit(output_dir: Path) -> str:
    from moveit_gui.main import _require_vtk_view_deps

    _require_vtk_view_deps()
    from moveit_gui.main_window import MainWindow

    window = MainWindow()
    return _capture_widget(window, output_dir / "legacy-tool-path-planning.png", 1280, 720)


def _capture_registration(legacy_root: Path, output_dir: Path) -> str:
    registration_root = legacy_root / "workpiece_registration_app"
    sys.path.insert(0, str(registration_root))
    from registration_app.main_window import MainWindow

    window = MainWindow()
    return _capture_widget(window, output_dir / "legacy-tool-registration.png", 1280, 820)


def main() -> int:
    args = _parser().parse_args()
    legacy_root = args.legacy_root.resolve()
    output_dir = args.output_dir.resolve()
    if not (legacy_root / "main_qml.py").is_file():
        raise SystemExit(f"not a legacy project root: {legacy_root}")
    output_dir.mkdir(parents=True, exist_ok=True)

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QSG_RHI_BACKEND", "software")
    os.environ.setdefault("QT_API", "pyside6")
    sys.path.insert(0, str(legacy_root))
    os.chdir(legacy_root)

    from welding_app.qt_runtime import configure_qt_runtime_paths

    configure_qt_runtime_paths()
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)

    results: dict[str, object] = {"legacy_root": str(legacy_root), "captured": [], "errors": {}}
    captures: list[str] = results["captured"]  # type: ignore[assignment]
    targets = (
        ("qml-pages", lambda: _capture_qml_pages(legacy_root, output_dir)),
        ("hybrid-pages", lambda: _capture_hybrid_pages(output_dir)),
        ("workpiece-preview", lambda: _capture_workpiece_preview(legacy_root, output_dir)),
        ("path-planning", lambda: _capture_moveit(output_dir)),
        ("registration", lambda: _capture_registration(legacy_root, output_dir)),
    )
    selected = targets if args.target == "all" else tuple(item for item in targets if item[0] == args.target)
    for target, function in selected:
        try:
            value = function()
            captures.extend(value if isinstance(value, list) else [value])
        except Exception as error:  # capture remaining independent targets
            results["errors"][target] = {  # type: ignore[index]
                "message": str(error),
                "traceback": traceback.format_exc(),
            }
        finally:
            (output_dir / f"capture-result-{target}.json").write_text(
                json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    return 0 if not results["errors"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
