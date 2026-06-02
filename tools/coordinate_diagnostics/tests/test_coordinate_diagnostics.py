from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from tools.coordinate_diagnostics.diagnostics import (
    CandidateResult,
    diagnose_coordinate_chain,
    load_xyz_csv,
)


def test_diagnose_coordinate_chain_ranks_handeye_direction_by_reference_points() -> None:
    handeye = np.eye(4, dtype=float)
    handeye[:3, 3] = [10.0, -20.0, 5.0]
    camera_points = np.array(
        [
            [0.0, 0.0, 0.0],
            [100.0, 0.0, 0.0],
            [0.0, 50.0, 0.0],
        ],
        dtype=float,
    )
    expected_base = camera_points + np.array([110.0, 180.0, 305.0])

    report = diagnose_coordinate_chain(
        camera_points=camera_points,
        base_points=expected_base,
        tcp_xyzrpy=(100.0, 200.0, 300.0, 0.0, 0.0, 0.0),
        handeye_matrix=handeye,
    )

    assert report.best.name == "tcp_xyz_extrinsic_deg @ handeye"
    assert report.best.rmse_mm < 1e-9
    assert report.candidates[0].rmse_mm <= report.candidates[1].rmse_mm
    assert all(isinstance(candidate, CandidateResult) for candidate in report.candidates)


def test_diagnose_coordinate_chain_can_identify_inverse_handeye_semantics() -> None:
    handeye = np.eye(4, dtype=float)
    handeye[:3, 3] = [20.0, 0.0, 0.0]
    camera_points = np.array([[0.0, 0.0, 0.0], [30.0, 0.0, 0.0]], dtype=float)
    expected_base = camera_points - np.array([20.0, 0.0, 0.0])

    report = diagnose_coordinate_chain(
        camera_points=camera_points,
        base_points=expected_base,
        tcp_xyzrpy=(0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
        handeye_matrix=handeye,
    )

    assert report.best.name == "tcp_xyz_extrinsic_deg @ inv(handeye)"
    assert report.best.rmse_mm < 1e-9


def test_load_xyz_csv_reads_headerless_xyz_points(tmp_path: Path) -> None:
    csv_path = tmp_path / "points.csv"
    csv_path.write_text("1,2,3\n4,5,6\n", encoding="utf-8")

    points = load_xyz_csv(csv_path)

    np.testing.assert_allclose(points, [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])


def test_cli_writes_json_report(tmp_path: Path) -> None:
    handeye_path = tmp_path / "EHMatrix.txt"
    handeye_path.write_text(
        "\n".join(
            [
                "1",
                "0",
                "0",
                "10",
                "0",
                "1",
                "0",
                "0",
                "0",
                "0",
                "1",
                "0",
                "0",
                "0",
                "0",
                "1",
            ]
        ),
        encoding="utf-8",
    )
    camera_csv = tmp_path / "camera.csv"
    camera_csv.write_text("0,0,0\n100,0,0\n", encoding="utf-8")
    base_csv = tmp_path / "base.csv"
    base_csv.write_text("10,0,0\n110,0,0\n", encoding="utf-8")
    output_json = tmp_path / "report.json"

    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.coordinate_diagnostics.main",
            "--handeye",
            str(handeye_path),
            "--tcp",
            "0,0,0,0,0,0",
            "--camera-points",
            str(camera_csv),
            "--base-points",
            str(base_csv),
            "--output-json",
            str(output_json),
        ],
        cwd=Path(__file__).resolve().parents[3],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )

    payload = json.loads(output_json.read_text(encoding="utf-8"))
    assert payload["best"]["name"] == "tcp_xyz_extrinsic_deg @ handeye"
    assert payload["best"]["rmse_mm"] < 1e-9
    assert "Coordinate chain diagnosis" in completed.stdout
