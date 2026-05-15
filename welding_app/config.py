from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = PROJECT_ROOT / "assets"
SDK_ROOT = PROJECT_ROOT / "sdk"
RUNTIME_ROOT = PROJECT_ROOT / "runtime"
PATCHED_MODEL_DIR = RUNTIME_ROOT / "patched_models"
LOG_DIR = RUNTIME_ROOT / "logs"
# 任务执行页「拍照保存点云」默认输出目录（与仿真/补丁同位于 runtime，便于归档）
CAPTURED_POINT_CLOUD_DIR = RUNTIME_ROOT / "captured_point_clouds"

APP_NAME = "邦普工业自动化焊接执行软件"
APP_VERSION = "V1.0.0"
DEFAULT_USER = "admin"

# 真实硬件后端；可用环境变量覆盖，便于替换机器人或相机厂家实现。
DEFAULT_HARDWARE_ROBOT_BACKEND = os.environ.get("QIYU_ROBOT_BACKEND", "rceshi_jaka")
DEFAULT_HARDWARE_CAMERA_BACKEND = os.environ.get("QIYU_CAMERA_BACKEND", "rceshi_vsensor")
DEFAULT_HARDWARE_ROBOT_IP = os.environ.get("QIYU_ROBOT_IP", "192.168.1.10")
DEFAULT_HARDWARE_CAMERA_DEVICE_INDEX = int(os.environ.get("QIYU_CAMERA_DEVICE_INDEX", "0"))


def ensure_runtime_dirs() -> None:
    PATCHED_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    CAPTURED_POINT_CLOUD_DIR.mkdir(parents=True, exist_ok=True)
