from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path


MODEL_XMLS = (
    Path("assets/jaka_A5/jaka_a5.xml"),
    Path("assets/jaka_A5_rvbust/jaka_a5_rvbust.xml"),
)

TEACH_PENDANT_LIMITS_DEG = {
    "Joint_1": (-360.0, 360.0),
    "Joint_2": (-85.0, 265.0),
    "Joint_3": (-175.0, 175.0),
    "Joint_4": (-85.0, 265.0),
    "Joint_5": (-360.0, 360.0),
    "Joint_6": (-190.0, 10.0),
}


def _parse_range(value: str) -> tuple[float, float]:
    lo, hi = value.split()
    return float(lo), float(hi)


def _assert_range_matches_degrees(actual: tuple[float, float], expected_deg: tuple[float, float]) -> None:
    expected = tuple(math.radians(x) for x in expected_deg)
    assert math.isclose(actual[0], expected[0], abs_tol=1e-6)
    assert math.isclose(actual[1], expected[1], abs_tol=1e-6)


def test_jaka_xml_joint_and_actuator_limits_match_teach_pendant() -> None:
    for xml_path in MODEL_XMLS:
        root = ET.parse(xml_path).getroot()

        for joint_name, expected_deg in TEACH_PENDANT_LIMITS_DEG.items():
            joint = root.find(f".//joint[@name='{joint_name}']")
            assert joint is not None, f"{xml_path}: missing {joint_name}"
            _assert_range_matches_degrees(_parse_range(joint.attrib["range"]), expected_deg)

            actuator = root.find(f".//position[@joint='{joint_name}']")
            assert actuator is not None, f"{xml_path}: missing actuator for {joint_name}"
            _assert_range_matches_degrees(_parse_range(actuator.attrib["ctrlrange"]), expected_deg)
