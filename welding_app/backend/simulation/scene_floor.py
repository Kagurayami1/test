"""为无场景地板的机械臂 XML 注入与 unitree_go2/scene.xml 相同的棋盘格地面。"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

# 与 assets/unitree_go2/scene.xml 中地面一致的资源与世界体条目
_FLOOR_TEXTURES_AND_MATERIAL = """
<texture type="skybox" builtin="gradient" rgb1="0.3 0.5 0.7" rgb2="0 0 0" width="512" height="3072"/>
<texture type="2d" name="groundplane" builtin="checker" mark="edge" rgb1="0.2 0.3 0.4" rgb2="0.1 0.2 0.3" markrgb="0.8 0.8 0.8" width="300" height="300"/>
<material name="groundplane" texture="groundplane" texuniform="true" texrepeat="5 5" reflectance="0.2"/>
"""

_FLOOR_LIGHT_AND_GEOM = """
<light pos="0 0 1.5" dir="0 0 -1" directional="true"/>
<geom name="floor" size="0 0 0.05" type="plane" material="groundplane"/>
"""


def _worldbody_has_floor_plane(worldbody: ET.Element | None) -> bool:
    """已有名为 floor 的平面，不再重复添加。"""
    if worldbody is None:
        return False
    for geom in worldbody.findall("geom"):
        if geom.get("name") == "floor" and geom.get("type") == "plane":
            return True
    return False


def _xml_root_has_go2_checker_floor(worldbody: ET.Element | None) -> bool:
    if worldbody is None:
        return False
    for geom in worldbody.findall("geom"):
        if geom.get("name") == "floor" and geom.get("type") == "plane":
            if geom.get("material") == "groundplane":
                return True
    return False


def _asset_has_groundplane(root: ET.Element) -> bool:
    asset = root.find("asset")
    if asset is None:
        return False
    for m in asset.findall("material"):
        if m.get("name") == "groundplane":
            return True
    return False


def _append_floor_assets(asset_el: ET.Element) -> None:
    wrapper = ET.fromstring(f"<asset>{_FLOOR_TEXTURES_AND_MATERIAL}</asset>")
    for child in list(wrapper):
        asset_el.append(child)


def _prepend_floor_worldbody(wb: ET.Element) -> None:
    frag = ET.fromstring(f"<worldbody>{_FLOOR_LIGHT_AND_GEOM}</worldbody>")
    children = list(frag)
    for i, child in enumerate(children):
        wb.insert(i, child)


def inject_go2_style_floor(model_path: Path, output_path: Path) -> None:
    """将 Go2 场景同款棋盘地面写入 output_path（基于 model_path 解析）。"""
    tree = ET.parse(str(model_path))
    root = tree.getroot()
    wb = root.find("worldbody")
    if wb is None:
        wb = ET.SubElement(root, "worldbody")

    if _xml_root_has_go2_checker_floor(wb):
        text = ET.tostring(root, encoding="unicode")
        output_path.write_text(text, encoding="utf-8")
        return

    if not _asset_has_groundplane(root):
        asset = root.find("asset")
        if asset is None:
            # 插在 default 之后、worldbody 之前较稳妥
            insert_idx = 0
            for i, child in enumerate(root):
                if child.tag == "worldbody":
                    insert_idx = i
                    break
                insert_idx = i + 1
            asset = ET.Element("asset")
            root.insert(insert_idx, asset)
        _append_floor_assets(asset)

    _prepend_floor_worldbody(wb)

    text = ET.tostring(root, encoding="unicode")
    if not text.strip().startswith("<?xml"):
        text = '<?xml version="1.0" encoding="utf-8"?>\n' + text
    output_path.write_text(text, encoding="utf-8")


def resolve_model_xml_with_scene_floor(
    model_path: Path,
    model_key: str,
    *,
    arm_model_keys: frozenset[str] | None = None,
) -> Path:
    """四足 scene 已含地面则原样返回；机械臂等注入后返回缓存 XML 路径。"""
    if arm_model_keys is None:
        arm_model_keys = frozenset({"ur5e", "panda", "kuka"})

    if model_key not in arm_model_keys:
        return model_path

    tree = ET.parse(str(model_path))
    root = tree.getroot()
    wb = root.find("worldbody")
    if _worldbody_has_floor_plane(wb):
        return model_path

    out = model_path.parent / "_patched_go2_floor.xml"
    inject_go2_style_floor(model_path, out)
    return out
