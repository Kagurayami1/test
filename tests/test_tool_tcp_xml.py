from __future__ import annotations

import xml.etree.ElementTree as ET

from welding_app.backend.simulation.tool_tcp_xml import inject_tool_tcp_marker


def test_inject_tool_tcp_marker_adds_site_to_matching_link6_model(tmp_path) -> None:
    source = tmp_path / "source.xml"
    output = tmp_path / "output.xml"
    source.write_text(
        """
<mujoco>
  <worldbody>
    <body name="Link_6">
      <site name="attachment_site" pos="0 0 -0.040"/>
    </body>
  </worldbody>
</mujoco>
""",
        encoding="utf-8",
    )

    inject_tool_tcp_marker(
        source,
        output,
        model_key="jaka_A5_rvbust",
    )

    root = ET.parse(output).getroot()
    link6 = root.find(".//body[@name='Link_6']")
    assert link6 is not None
    site = link6.find("site[@name='tool_tcp_site']")
    assert site is not None
    assert site.get("pos") == "-0.000170 0.000501 -0.188467"
    assert link6.find("geom[@name='tool_tcp_marker']") is None
    assert link6.find("geom[@name='link6_axis_x_marker']") is None


def test_inject_tool_tcp_marker_does_not_modify_other_models(tmp_path) -> None:
    source = tmp_path / "source.xml"
    output = tmp_path / "output.xml"
    xml = "<mujoco><worldbody><body name='Link_6'/></worldbody></mujoco>"
    source.write_text(xml, encoding="utf-8")

    result = inject_tool_tcp_marker(
        source,
        output,
        model_key="ur5e",
    )

    assert result == source
    assert not output.exists()


def test_inject_tool_tcp_marker_patches_included_robot_xml(tmp_path) -> None:
    scene = tmp_path / "scene.xml"
    robot = tmp_path / "robot.xml"
    output = tmp_path / "scene_out.xml"
    scene.write_text("<mujoco><include file='robot.xml'/><worldbody/></mujoco>", encoding="utf-8")
    robot.write_text(
        "<mujoco><worldbody><body name='Link_6'><site name='attachment_site'/></body></worldbody></mujoco>",
        encoding="utf-8",
    )

    result = inject_tool_tcp_marker(
        scene,
        output,
        model_key="jaka_A5_rvbust",
    )

    assert result == output
    root = ET.parse(output).getroot()
    include = root.find("include")
    assert include is not None
    patched_robot = tmp_path / include.get("file")
    assert patched_robot.exists()
    robot_root = ET.parse(patched_robot).getroot()
    assert robot_root.find(".//site[@name='tool_tcp_site']") is not None
