from __future__ import annotations

import numpy as np

from welding_app.backend.vision.handeye import load_handeye_matrix
from welding_app.backend.vision.overlay_config import (
    PointCloudOverlayConfig,
    apply_camera_frame_fixes,
    apply_point_cloud_overlay_config,
)
from welding_app.backend.vision.point_cloud_alignment import (
    camera_points_to_mujoco_sim,
    camera_points_to_robot_base,
)
from welding_app.backend.vision.point_cloud_overlay import transform_capture_to_mujoco_sim
from welding_app.io.pcd import PcdCloud, subsample_pcd_cloud


def test_load_legacy_handeye_matrix(tmp_path):
    path = tmp_path / "EHMatrix.txt"
    path.write_text(
        "\n".join(
            [
                "1", "0", "0", "10",
                "0", "1", "0", "20",
                "0", "0", "1", "30",
                "0", "0", "0", "1",
            ]
        ),
        encoding="utf-8",
    )

    matrix = load_handeye_matrix(path)

    assert matrix.shape == (4, 4)
    np.testing.assert_allclose(matrix[:3, 3], [10, 20, 30])


def test_camera_points_to_robot_base_uses_handeye_then_tcp_pose():
    handeye = np.eye(4)
    handeye[:3, 3] = [10, 0, 0]
    points = np.array([[1, 2, 3]], dtype=float)

    transformed = camera_points_to_robot_base(
        points,
        robot_tcp_xyzrpy=(100, 200, 300, 0, 0, 90),
        handeye_t_e_c=handeye,
        point_unit="mm",
        output_unit="mm",
    )

    np.testing.assert_allclose(transformed[0], [98, 211, 303], atol=1e-9)


def test_camera_points_to_mujoco_sim_is_base_frame_in_meters():
    points = np.array([[1000, 0, 0]], dtype=float)

    transformed = camera_points_to_mujoco_sim(
        points,
        robot_tcp_xyzrpy_mm_deg=(0, 0, 0, 0, 0, 0),
        handeye_t_e_c=np.eye(4),
        point_unit="mm",
    )

    np.testing.assert_allclose(transformed[0], [1.0, 0.0, 0.0])


def test_camera_frame_fixes_apply_before_handeye():
    points = np.array([[1.0, 2.0, 3.0]], dtype=float)
    fixed = apply_camera_frame_fixes(
        points,
        PointCloudOverlayConfig(camera_flip_z=True),
    )
    np.testing.assert_allclose(fixed[0], [1.0, 2.0, -3.0])


def test_point_cloud_overlay_config_applies_axis_flip_and_offset():
    points = np.array([[1.0, 2.0, 3.0]], dtype=float)

    transformed = apply_point_cloud_overlay_config(
        points,
        PointCloudOverlayConfig(flip_y=True, offset_m=(0.1, 0.2, 0.3)),
    )

    np.testing.assert_allclose(transformed[0], [1.1, -1.8, 3.3])


def test_transform_capture_pipeline(tmp_path):
    handeye = tmp_path / "EHMatrix.txt"
    handeye.write_text(
        "\n".join(["1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1"]),
        encoding="utf-8",
    )
    overlay = tmp_path / "overlay.json"
    overlay.write_text("{}", encoding="utf-8")
    pcd = tmp_path / "cap.pcd"
    pcd.write_text(
        "\n".join(
            [
                "# .PCD v0.7",
                "FIELDS x y z",
                "SIZE 4 4 4",
                "TYPE F F F",
                "COUNT 1 1 1",
                "WIDTH 1",
                "HEIGHT 1",
                "POINTS 1",
                "DATA ascii",
                "1000 0 0",
            ]
        ),
        encoding="utf-8",
    )

    result = transform_capture_to_mujoco_sim(
        pcd,
        robot_tcp_xyzrpy_mm_deg=(0, 0, 0, 0, 0, 0),
        handeye_path=handeye,
        overlay_config_path=overlay,
    )

    assert result.point_count == 1
    np.testing.assert_allclose(result.points_m[0], [1.0, 0.0, 0.0])


def test_transform_capture_pipeline_applies_local_yaw_about_cloud_center(tmp_path):
    handeye = tmp_path / "EHMatrix.txt"
    handeye.write_text(
        "\n".join(["1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1", "0", "0", "0", "0", "1"]),
        encoding="utf-8",
    )
    overlay = tmp_path / "overlay.json"
    overlay.write_text('{"local_yaw_deg": 90}', encoding="utf-8")
    pcd = tmp_path / "cap.pcd"
    pcd.write_text(
        "\n".join(
            [
                "# .PCD v0.7",
                "FIELDS x y z",
                "SIZE 4 4 4",
                "TYPE F F F",
                "COUNT 1 1 1",
                "WIDTH 2",
                "HEIGHT 1",
                "POINTS 2",
                "DATA ascii",
                "1000 0 0",
                "2000 0 0",
            ]
        ),
        encoding="utf-8",
    )

    result = transform_capture_to_mujoco_sim(
        pcd,
        robot_tcp_xyzrpy_mm_deg=(0, 0, 0, 0, 0, 0),
        handeye_path=handeye,
        overlay_config_path=overlay,
    )

    assert result.point_count == 2
    np.testing.assert_allclose(result.points_m[0], [1.5, -0.5, 0.0], atol=1e-12)
    np.testing.assert_allclose(result.points_m[1], [1.5, 0.5, 0.0], atol=1e-12)
    np.testing.assert_allclose(result.points_m.mean(axis=0), [1.5, 0.0, 0.0], atol=1e-12)


def test_subsample_pcd_cloud_caps_count_and_preserves_colors():
    n = 100
    points = np.arange(n * 3, dtype=float).reshape(n, 3)
    colors = np.tile(np.array([[10, 20, 30]], dtype=np.uint8), (n, 1))
    cloud = PcdCloud(points=points, colors=colors)

    out = subsample_pcd_cloud(cloud, 25, seed=0)

    assert len(out.points) == 25
    assert out.colors is not None
    assert len(out.colors) == 25
