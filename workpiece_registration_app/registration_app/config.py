from __future__ import annotations

from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RESULT_PATH = REPOSITORY_ROOT / "runtime" / "workpiece_registration" / "latest_workpiece_pose.json"
DEFAULT_STL_SAMPLE_POINTS = 80_000
DEFAULT_DISPLAY_POINTS = 120_000
