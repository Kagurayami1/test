from __future__ import annotations

from pathlib import Path

from welding_app.config import WORKPIECE_PCD_PREVIEW_MAX_POINTS
from welding_app.io.stl_catalog import StlCatalogEntry
from welding_app.views.geometry_view import GeometryView


def load_workpiece_geometry(view: GeometryView, entry: StlCatalogEntry) -> None:
    if entry.kind == "pcd":
        view.load_point_cloud(entry.path, max_points=WORKPIECE_PCD_PREVIEW_MAX_POINTS)
        return
    view.load_stl(entry.path)
