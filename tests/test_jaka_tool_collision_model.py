from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _link6(xml_path: Path) -> ET.Element:
    root = ET.parse(xml_path).getroot()
    body = root.find(".//body[@name='Link_6']")
    assert body is not None
    return body


def test_jaka_a5_link6_uses_tool_mesh_as_collision_hull() -> None:
    body = _link6(ROOT / "assets" / "jaka_A5" / "jaka_a5.xml")

    geom = body.find("geom[@name='link_6_tool_collision']")

    assert geom is not None
    assert geom.attrib["class"] == "collision"
    assert geom.attrib["type"] == "mesh"
    assert geom.attrib["mesh"] == "link_6_mesh"
    assert "quat" not in geom.attrib


def test_jaka_a5_rvbust_link6_has_camera_mount_and_torch_collision_geoms() -> None:
    body = _link6(ROOT / "assets" / "jaka_A5_rvbust" / "jaka_a5_rvbust.xml")

    camera = body.find("geom[@name='tool_camera_collision']")
    mount = body.find("geom[@name='tool_mount_collision']")
    torch = body.find("geom[@name='tool_torch_collision']")

    assert camera is not None
    assert camera.attrib["class"] == "collision"
    assert camera.attrib["type"] == "box"

    assert mount is not None
    assert mount.attrib["class"] == "collision"
    assert mount.attrib["type"] == "box"

    assert torch is not None
    assert torch.attrib["class"] == "collision"
    assert torch.attrib["type"] == "capsule"


def test_jaka_a5_rvbust_tool_collision_geoms_are_tight_proxies() -> None:
    body = _link6(ROOT / "assets" / "jaka_A5_rvbust" / "jaka_a5_rvbust.xml")

    camera = body.find("geom[@name='tool_camera_collision']")
    mount = body.find("geom[@name='tool_mount_collision']")
    torch = body.find("geom[@name='tool_torch_collision']")

    assert camera is not None
    camera_size = [float(value) for value in camera.attrib["size"].split()]
    assert camera_size[0] <= 0.055
    assert camera_size[1] <= 0.040
    assert camera_size[2] <= 0.030

    assert mount is not None
    mount_size = [float(value) for value in mount.attrib["size"].split()]
    assert mount_size[0] <= 0.040
    assert mount_size[1] <= 0.010
    assert mount_size[2] <= 0.045

    assert torch is not None
    assert float(torch.attrib["size"]) <= 0.008
