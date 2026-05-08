from __future__ import annotations

import os
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
DEFAULT_UR5E_XML = _REPO / "assets" / "universal_robots_ur5e" / "ur5e.xml"


def default_model_xml() -> str:
    p = os.environ.get("MOVEIT_GUI_MODEL_XML", str(DEFAULT_UR5E_XML))
    return str(Path(p).resolve())
