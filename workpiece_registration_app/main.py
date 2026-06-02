from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication


APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from registration_app.main_window import MainWindow  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.resize(1280, 820)
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
