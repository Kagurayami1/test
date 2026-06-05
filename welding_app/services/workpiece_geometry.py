from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from welding_app.config import WORKPIECE_PCD_PREVIEW_MAX_POINTS
from welding_app.io.stl_catalog import StlCatalogEntry
from welding_app.io.workpiece_alignment import stl_alignment_offset_mm


@dataclass(frozen=True)
class WorkpieceGeometryPlan:
    kind: str
    path: Path
    max_points: int | None = None
    translation_mm: np.ndarray | None = None


def resolve_workpiece_geometry(entry: StlCatalogEntry) -> WorkpieceGeometryPlan:
    if entry.kind == "pcd":
        return WorkpieceGeometryPlan(
            kind="pcd",
            path=entry.path,
            max_points=WORKPIECE_PCD_PREVIEW_MAX_POINTS,
        )
    return WorkpieceGeometryPlan(
        kind="stl",
        path=entry.path,
        translation_mm=stl_alignment_offset_mm(entry.path),
    )
