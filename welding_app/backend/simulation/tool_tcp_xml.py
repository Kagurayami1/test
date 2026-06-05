from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from welding_app.config import PATCHED_MODEL_DIR

_SUPPORTED_MODELS = {"jaka_A5_rvbust"}
# Controller TCP calibration: X=-0.170 mm, Y=1.501 mm.
# Z remains aligned to the visual Rvbust Link_6 torch tip in the MuJoCo Link_6 frame.
_TOOL_TCP_POS_M = (-0.000170, 0.001501, -0.188467)
_TOOL_TCP_NAMES = {
    "tool_tcp_site",
    "tool_tcp_marker",
}


def _format_pos(values) -> str:
    return " ".join(f"{float(v):.6f}" for v in values)


def _remove_existing_markers(link6: ET.Element) -> None:
    for child in list(link6):
        name = child.get("name")
        if name in _TOOL_TCP_NAMES or (name or "").endswith("_test"):
            link6.remove(child)


def _make_meshdir_absolute(root: ET.Element, xml_dir: Path) -> None:
    compiler = root.find("compiler")
    if compiler is None:
        return
    meshdir = compiler.get("meshdir")
    if not meshdir:
        return
    mesh_path = Path(meshdir)
    if not mesh_path.is_absolute():
        compiler.set("meshdir", (xml_dir / mesh_path).resolve().as_posix())


def _append_marker_to_link6(root: ET.Element) -> bool:
    link6 = root.find(".//body[@name='Link_6']")
    if link6 is None:
        return False

    _remove_existing_markers(link6)
    pos = _format_pos(_TOOL_TCP_POS_M)

    site = ET.SubElement(link6, "site")
    site.set("name", "tool_tcp_site")
    site.set("pos", pos)
    site.set("size", "0.001")
    site.set("rgba", "1 0.8 0.05 0")
    return True


def _write_xml(root: ET.Element, output_path: Path) -> None:
    text = ET.tostring(root, encoding="unicode")
    if not text.strip().startswith("<?xml"):
        text = '<?xml version="1.0" encoding="utf-8"?>\n' + text
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")


def inject_tool_tcp_marker(
    model_path: Path,
    output_path: Path,
    *,
    model_key: str,
) -> Path:
    if model_key not in _SUPPORTED_MODELS:
        return model_path

    tree = ET.parse(str(model_path))
    root = tree.getroot()
    if _append_marker_to_link6(root):
        _make_meshdir_absolute(root, model_path.parent)
        _write_xml(root, output_path)
        return output_path

    for include in root.findall("include"):
        include_file = include.get("file")
        if not include_file:
            continue
        include_path = Path(include_file)
        if not include_path.is_absolute():
            include_path = model_path.parent / include_path
        if not include_path.exists():
            continue
        include_tree = ET.parse(str(include_path))
        include_root = include_tree.getroot()
        if not _append_marker_to_link6(include_root):
            continue
        _make_meshdir_absolute(include_root, include_path.parent)
        patched_include = output_path.with_name(
            f"{output_path.stem}_{include_path.stem}_tool_tcp{include_path.suffix}"
        )
        _write_xml(include_root, patched_include)
        include.set("file", patched_include.resolve().as_posix())
        _write_xml(root, output_path)
        return output_path

    return model_path


def resolve_model_xml_with_tool_tcp(model_path: Path, model_key: str) -> Path:
    output_path = PATCHED_MODEL_DIR / f"{model_key}_tool_tcp.xml"
    return inject_tool_tcp_marker(
        model_path,
        output_path,
        model_key=model_key,
    )
