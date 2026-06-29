from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS
from welding_app.config import DEFAULT_SIM_MODEL_KEY


MODEL_DIR = Path("assets/jaka_ros")
MODEL_XML = MODEL_DIR / "jaka_ros.xml"
SCENE_XML = MODEL_DIR / "scene.xml"


def _floats(value: str) -> np.ndarray:
    return np.fromstring(value, sep=" ", dtype=np.float64)


def test_jaka_ros_is_registered_without_changing_default_model() -> None:
    assert DEFAULT_SIM_MODEL_KEY == "jaka_A5_rvbust"
    assert AVAILABLE_MODELS["jaka_ros"]["xml_file"] == "jaka_ros/scene.xml"
    assert AVAILABLE_MODELS["jaka_ros"]["joints"] == 6


def test_jaka_ros_xml_preserves_official_urdf_joint_chain() -> None:
    root = ET.parse(MODEL_XML).getroot()
    expected = {
        "joint_1": ("0 -0.00022535 0.12015", "0 0 1", (-6.28, 6.28)),
        "joint_2": ("0 0 0", "0 0 1", (-1.48, 4.628)),
        "joint_3": ("0.43 0 0", "0 0 1", (-3.05, 3.05)),
        "joint_4": ("0.3685 0 -0.115", "0 0 1", (-1.48, 4.62)),
        "joint_5": ("0 -0.1135 0", "0 0 1", (-6.28, 6.28)),
        "joint_6": ("0 0.107 0", "-0.00010901 0 1", (-6.28, 6.28)),
    }
    for joint_name, (body_pos, axis, limits) in expected.items():
        joint = root.find(f".//joint[@name='{joint_name}']")
        assert joint is not None
        body = next(body for body in root.findall(".//body") if joint in list(body))
        np.testing.assert_allclose(_floats(body.attrib["pos"]), _floats(body_pos), atol=1e-9)
        np.testing.assert_allclose(_floats(joint.attrib["axis"]), _floats(axis), atol=1e-9)
        np.testing.assert_allclose(_floats(joint.attrib["range"]), limits, atol=1e-9)


def test_jaka_ros_preserves_official_tool_and_tcp_fixed_transforms() -> None:
    root = ET.parse(MODEL_XML).getroot()
    tool_link = root.find(".//body[@name='tool_link']")
    tcp_link = root.find(".//body[@name='tcp_link']")

    assert tool_link is not None
    assert tcp_link is not None
    np.testing.assert_allclose(_floats(tool_link.attrib["pos"]), [0.0, 0.0, -0.037])
    np.testing.assert_allclose(
        _floats(tool_link.attrib["quat"]),
        [-0.140718573931, 0.0, 0.0, 0.990049636610],
        atol=1e-12,
    )
    np.testing.assert_allclose(_floats(tcp_link.attrib["pos"]), [0.0, 0.0, 0.189])
    assert tcp_link.find("site[@name='tool_tcp_site']") is not None
    assert tcp_link.find("site[@name='attachment_site']") is not None


def test_jaka_ros_scene_and_meshes_exist() -> None:
    assert SCENE_XML.exists()
    assert (MODEL_DIR / "urdf" / "jaka_a5.urdf").exists()
    for mesh_name in ("base_link.STL", "J1.STL", "J2.STL", "J3.STL", "J4.STL", "J5.STL", "J6.STL", "tool_link.STL"):
        assert (MODEL_DIR / "meshes" / mesh_name).exists()


def test_jaka_ros_model_loads_in_mujoco() -> None:
    import mujoco

    model = mujoco.MjModel.from_xml_path(str(SCENE_XML.resolve()))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    assert model.njnt == 6
    assert model.nu == 6
    tcp_site_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "tool_tcp_site")
    assert tcp_site_id >= 0
    np.testing.assert_allclose(
        data.site_xpos[tcp_site_id],
        [0.79848834, -0.14422493, 0.00664908],
        atol=2e-8,
    )
    np.testing.assert_allclose(
        data.site_xmat[tcp_site_id].reshape(3, 3),
        [
            [-0.960396565790, 0.278636746355, 0.0],
            [0.000001023490, 0.000003527734, -0.999999999993],
            [-0.278636746353, -0.960396565783, -0.000003673205],
        ],
        atol=2e-9,
    )
    assert math.isfinite(float(model.stat.extent))
