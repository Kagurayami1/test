from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path

from welding_app.config import PATCHED_MODEL_DIR
from welding_app.io.workpiece_pose_result import LoadedWorkpiecePoseResult


def resolve_model_xml_with_workpiece_pose(
    model_path: Path,
    model_key: str,
    pose_result: LoadedWorkpiecePoseResult,
) -> Path:
    cache_root = Path(os.environ.get("QIYU_PATCHED_MODEL_DIR", PATCHED_MODEL_DIR))
    cache_root.mkdir(parents=True, exist_ok=True)
    output_path = cache_root / f"{model_key}_registered_workpiece.xml"
    inject_workpiece_pose(model_path, output_path, pose_result)
    return output_path


def inject_workpiece_pose(
    model_path: Path,
    output_path: Path,
    pose_result: LoadedWorkpiecePoseResult,
) -> None:
    tree = ET.parse(str(model_path))
    root = tree.getroot()
    _make_compiler_meshdir_absolute(root, model_path.parent)

    asset = root.find("asset")
    if asset is None:
        asset = _insert_asset_before_worldbody(root)
    _remove_named_children(asset, "mesh", "registered_workpiece_mesh")
    mesh = ET.SubElement(asset, "mesh")
    mesh.set("name", "registered_workpiece_mesh")
    mesh.set("file", pose_result.stl_path.resolve().as_posix())
    mesh.set("scale", "0.001 0.001 0.001")

    worldbody = root.find("worldbody")
    if worldbody is None:
        worldbody = ET.SubElement(root, "worldbody")
    _remove_named_children(worldbody, "body", "registered_workpiece")

    body = ET.SubElement(worldbody, "body")
    body.set("name", "registered_workpiece")
    body.set("pos", _format_float_triplet([value * 0.001 for value in pose_result.pos_mm]))
    body.set("quat", _format_float_triplet(pose_result.quat_wxyz, expected=4))

    geom = ET.SubElement(body, "geom")
    geom.set("name", "registered_workpiece_geom")
    geom.set("type", "mesh")
    geom.set("mesh", "registered_workpiece_mesh")
    geom.set("rgba", "0.2 0.75 1.0 0.65")
    geom.set("group", "2")
    geom.set("contype", "0")
    geom.set("conaffinity", "0")

    text = ET.tostring(root, encoding="unicode")
    if not text.strip().startswith("<?xml"):
        text = '<?xml version="1.0" encoding="utf-8"?>\n' + text
    output_path.write_text(text, encoding="utf-8")


def _make_compiler_meshdir_absolute(root: ET.Element, model_dir: Path) -> None:
    compiler = root.find("compiler")
    if compiler is None:
        return
    meshdir = compiler.get("meshdir")
    if not meshdir:
        return
    mesh_path = Path(meshdir)
    if not mesh_path.is_absolute():
        compiler.set("meshdir", (model_dir / mesh_path).resolve().as_posix())


def _insert_asset_before_worldbody(root: ET.Element) -> ET.Element:
    insert_idx = len(root)
    for index, child in enumerate(root):
        if child.tag == "worldbody":
            insert_idx = index
            break
    asset = ET.Element("asset")
    root.insert(insert_idx, asset)
    return asset


def _remove_named_children(parent: ET.Element, tag: str, name: str) -> None:
    for child in list(parent):
        if child.tag == tag and child.get("name") == name:
            parent.remove(child)


def _format_float_triplet(values: list[float], *, expected: int = 3) -> str:
    if len(values) != expected:
        raise ValueError(f"Expected {expected} values, got {len(values)}.")
    return " ".join(f"{float(value):.12g}" for value in values)
