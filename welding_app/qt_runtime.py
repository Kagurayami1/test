import os
import sys
from pathlib import Path


def configure_qt_runtime_paths() -> None:
    """Expose inherited conda Qt DLLs and plugins before importing PySide6."""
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
