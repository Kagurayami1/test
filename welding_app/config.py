from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = PROJECT_ROOT / "assets"
RUNTIME_ROOT = PROJECT_ROOT / "runtime"
PATCHED_MODEL_DIR = RUNTIME_ROOT / "patched_models"
LOG_DIR = RUNTIME_ROOT / "logs"

APP_NAME = "邦普工业自动化焊接执行软件"
APP_VERSION = "V1.0.0"
DEFAULT_USER = "admin"


def ensure_runtime_dirs() -> None:
    PATCHED_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
