from __future__ import annotations

from welding_app.io.stl_catalog import StlCatalogEntry
from welding_app.services.workpiece_geometry import resolve_workpiece_geometry
from welding_app.views.geometry_view import GeometryView


def load_workpiece_geometry(view: GeometryView, entry: StlCatalogEntry) -> None:
    plan = resolve_workpiece_geometry(entry)
    view.clear_workpiece_display()
    if plan.kind == "pcd":
        view.load_point_cloud(plan.path, max_points=plan.max_points)
        return
    view.load_stl(plan.path, translation_mm=plan.translation_mm)
