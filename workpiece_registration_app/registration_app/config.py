from __future__ import annotations

from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULT_PATH = REPOSITORY_ROOT / "runtime" / "workpiece_registration" / "latest_workpiece_pose.json"
DEFAULT_COARSE_MATRIX_PATH = REPOSITORY_ROOT / "runtime" / "workpiece_registration" / "coarse_initial_matrix.json"
PROFILE_DIR = REPOSITORY_ROOT / "workpiece_registration_app" / "configs" / "registration_profiles"
DEFAULT_PROFILE_PATH = PROFILE_DIR / "default.json"
# 一键默认加载：跳过文件选择对话框，直接加载固定的 STL 与粗配准初值矩阵。
DEFAULT_STL_PATH = REPOSITORY_ROOT / "resources" / "stl" / "减速机支座B(2).STL"
DEFAULT_INITIAL_COARSE_MATRIX_PATH = REPOSITORY_ROOT / "resources" / "recgtl" / "coarse_initial_matrix.json"
DEFAULT_STL_SAMPLE_POINTS = 80_000
DEFAULT_DISPLAY_POINTS = 120_000

# Top-down capture: prefer STL top faces and the highest visible target layer.
TOP_DOWN_REGISTRATION = True
TOP_DOWN_STL_MIN_NORMAL_Z = 0.2
TOP_DOWN_LAYER_GRID_MM = 3.0
TOP_DOWN_LAYER_Z_BAND_MM = 4.0
