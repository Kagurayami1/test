from __future__ import annotations

from welding_app.config import PROJECT_ROOT


def load_app_style() -> str:
    style_dir = PROJECT_ROOT / "resources" / "styles"
    parts: list[str] = []
    scrollbars = style_dir / "scrollbars.qss"
    if scrollbars.is_file():
        parts.append(scrollbars.read_text(encoding="utf-8"))
    parts.append((style_dir / "dark_industrial.qss").read_text(encoding="utf-8"))
    return "\n\n".join(parts)


def apply_app_style(app) -> None:
    """Fusion + global QSS（Windows 下滚动条样式更一致）。"""
    app.setStyle("Fusion")
    app.setStyleSheet(load_app_style())
