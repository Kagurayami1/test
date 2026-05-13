"""Prepare ``PATH`` / ``sys.path`` / ``add_dll_directory`` for a vendor SDK drop folder."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def prepend_bundle_search_path(bundle_dir: Path) -> None:
    """Make a single directory visible to ``import`` and Windows DLL loading."""
    if not bundle_dir.is_dir():
        return
    resolved = str(bundle_dir.resolve())
    if resolved not in sys.path:
        sys.path.insert(0, resolved)
    sep = os.pathsep
    head = os.environ.get("PATH", "")
    if resolved not in head.split(sep):
        os.environ["PATH"] = resolved + sep + head
    if hasattr(os, "add_dll_directory"):
        try:
            os.add_dll_directory(resolved)
        except (OSError, FileNotFoundError):
            pass
