from __future__ import annotations

from welding_app.config import PROJECT_ROOT


def load_app_style() -> str:
    qss_path = PROJECT_ROOT / "resources" / "styles" / "dark_industrial.qss"
    return qss_path.read_text(encoding="utf-8")


APP_STYLE = load_app_style()
