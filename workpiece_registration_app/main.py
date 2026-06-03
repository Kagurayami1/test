from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication


APP_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = APP_ROOT.parent
for path in (PROJECT_ROOT, APP_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from registration_app.main_window import MainWindow  # noqa: E402
from registration_app.services.hardware_capture import shutdown_hardware  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    app.aboutToQuit.connect(shutdown_hardware)
    window = MainWindow()
    window.resize(1280, 820)
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
