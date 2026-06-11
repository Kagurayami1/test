from __future__ import annotations

import hashlib
import math
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from welding_app.backend.vision.math_utils import project_to_rotation_matrix
from welding_app.backend.vision.overlay_config import (
    local_yaw_rotation_matrix,
    load_point_cloud_overlay_config,
    sim_display_homogeneous_matrix,
)
from welding_app.backend.simulation.workpiece_collision_proxy import (
    WorkpieceCollisionPart,
    default_proxy_path_for_stl,
    load_workpiece_collision_proxy,
)
from welding_app.config import DEFAULT_HANDEYE_MATRIX_PATH, POINT_CLOUD_OVERLAY_CONFIG_PATH, RUNTIME_ROOT
from welding_app.io.workpiece_pose_result import (
    LoadedWorkpiecePoseResult,
    resolve_pose_result_to_robot_base,
)

WORKPIECE_MESH_CACHE_DIR = RUNTIME_ROOT / "workpiece_meshes"


def resolve_model_xml_with_workpiece_pose(
    model_path: Path,
    model_key: str,
    pose_result: LoadedWorkpiecePoseResult,
) -> Path:
    # 与 scene.xml 同目录，保留 include / meshdir 等相对路径可被 MuJoCo 正确解析。
    output_path = model_path.with_name(f"{model_path.stem}_registered_workpiece.xml")
    inject_workpiece_pose(model_path, output_path, pose_result)
    return output_path


def inject_workpiece_pose(
    model_path: Path,
    output_path: Path,
    pose_result: LoadedWorkpiecePoseResult,
    *,
    handeye_path: Path | None = None,
    capture_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float] | None = None,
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
    mesh.set("file", mesh_path_for_mujoco(pose_result.stl_path).as_posix())
    signs = pose_result.mesh_scale_signs
    mesh.set(
        "scale",
        _format_float_triplet(
            [0.001 * signs[0], 0.001 * signs[1], 0.001 * signs[2]]
        ),
    )

    worldbody = root.find("worldbody")
    if worldbody is None:
        worldbody = ET.SubElement(root, "worldbody")
    _remove_named_children(worldbody, "body", "registered_workpiece")

    body = ET.SubElement(worldbody, "body")
    body.set("name", "registered_workpiece")
    pos_m, quat_wxyz = mujoco_body_pose_from_pose_result(
        pose_result,
        handeye_path=handeye_path,
        capture_tcp_xyzrpy_mm_deg=capture_tcp_xyzrpy_mm_deg,
    )
    body.set("pos", _format_float_triplet(list(pos_m)))
    body.set("quat", _format_float_triplet(quat_wxyz, expected=4))

    proxy = _load_collision_proxy_if_available(pose_result.stl_path)

    geom = ET.SubElement(body, "geom")
    geom.set("name", "registered_workpiece_geom")
    geom.set("type", "mesh")
    geom.set("mesh", "registered_workpiece_mesh")
    geom.set("rgba", "0.15 0.7 1.0 1")
    geom.set("group", "2")
    visual_mesh_has_collision = pose_result.collision_enabled and proxy is None
    collision_value = "1" if visual_mesh_has_collision else "0"
    geom.set("contype", collision_value)
    geom.set("conaffinity", collision_value)

    if pose_result.collision_enabled and proxy is not None:
        for part in proxy.parts:
            _append_proxy_geom(body, part)

    text = ET.tostring(root, encoding="unicode")
    if not text.strip().startswith("<?xml"):
        text = '<?xml version="1.0" encoding="utf-8"?>\n' + text
    output_path.write_text(text, encoding="utf-8")


def mujoco_body_pose_from_pose_result(
    pose_result: LoadedWorkpiecePoseResult,
    *,
    overlay_config_path: Path | None = None,
    handeye_path: Path | None = None,
    capture_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float] | None = None,
) -> tuple[np.ndarray, list[float]]:
    """Convert exported STL pose into MuJoCo body pose (meters, wxyz).

    When ``frame`` is ``camera``, applies the same hand-eye + camera_flip chain as point cloud overlay::

        P_B = T_B_E(capture TCP) @ T_E_C @ T_cam_flip @ T_stl_cam @ P_stl
    """
    matrix_m = workpiece_transform_matrix_in_mujoco(
        pose_result,
        overlay_config_path=overlay_config_path,
        handeye_path=handeye_path,
        capture_tcp_xyzrpy_mm_deg=capture_tcp_xyzrpy_mm_deg,
    )
    # MuJoCo copies each mesh asset's mesh_pos / mesh_quat onto the geom. World
    # vertices are geom_xpos + geom_xmat @ V, which equals T_m @ P_stl when the
    # body pose is T_m — no extra mesh-frame correction is required.
    pos_m = matrix_m[:3, 3].copy()
    quat_wxyz = _rotation_matrix_to_quat_wxyz(matrix_m[:3, :3])
    return pos_m, quat_wxyz


def workpiece_transform_matrix_in_mujoco(
    pose_result: LoadedWorkpiecePoseResult,
    *,
    overlay_config_path: Path | None = None,
    handeye_path: Path | None = None,
    capture_tcp_xyzrpy_mm_deg: tuple[float, float, float, float, float, float] | None = None,
) -> np.ndarray:
    """Return 4x4 mapping STL coordinates (mm) to MuJoCo sim coordinates (m).

    MuJoCo mesh ``scale=0.001`` converts STL vertex mm to body-local meters before this
    body transform is applied.
    """
    robot_base = resolve_pose_result_to_robot_base(
        pose_result,
        handeye_path=handeye_path or DEFAULT_HANDEYE_MATRIX_PATH,
        capture_tcp_xyzrpy_mm_deg=capture_tcp_xyzrpy_mm_deg,
        overlay_config_path=overlay_config_path or POINT_CLOUD_OVERLAY_CONFIG_PATH,
    )
    matrix = np.asarray(robot_base.transform_4x4, dtype=float).copy()
    matrix[:3, 3] *= 0.001

    overlay = load_point_cloud_overlay_config(
        overlay_config_path or POINT_CLOUD_OVERLAY_CONFIG_PATH
    )
    sim_from_base = sim_display_homogeneous_matrix(overlay)
    if sim_from_base is not None:
        matrix = sim_from_base @ matrix

    flip = np.diag([overlay.signs[0], overlay.signs[1], overlay.signs[2], 1.0])
    offset = np.eye(4, dtype=float)
    offset[:3, 3] = np.asarray(overlay.offset_m, dtype=float)
    matrix = offset @ flip @ matrix
    local_yaw = _local_yaw_transform_for_mesh(pose_result.stl_path, overlay)
    if local_yaw is not None:
        matrix = matrix @ local_yaw
    return matrix


def _local_yaw_transform_for_mesh(
    stl_path: Path,
    overlay: object,
) -> np.ndarray | None:
    rotation = local_yaw_rotation_matrix(overlay)
    if rotation is None:
        return None

    center_m = _mesh_center_m(stl_path)
    transform = np.eye(4, dtype=float)
    about = np.eye(4, dtype=float)
    back = np.eye(4, dtype=float)
    transform[:3, :3] = rotation
    about[:3, 3] = center_m
    back[:3, 3] = -center_m
    return about @ transform @ back


def _mesh_center_m(stl_path: Path) -> np.ndarray:
    try:
        import pyvista as pv

        mesh = pv.read(str(mesh_path_for_mujoco(stl_path)))
        points = np.asarray(mesh.points, dtype=float)
        if points.size and np.isfinite(points).all():
            return points.mean(axis=0) * 0.001
    except Exception:
        pass
    return np.zeros(3, dtype=float)


def _rotation_matrix_to_quat_wxyz(rotation: np.ndarray) -> list[float]:
    projected = project_to_rotation_matrix(np.asarray(rotation, dtype=float))
    trace = float(np.trace(projected))
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        w = 0.25 * s
        x = (projected[2, 1] - projected[1, 2]) / s
        y = (projected[0, 2] - projected[2, 0]) / s
        z = (projected[1, 0] - projected[0, 1]) / s
    elif projected[0, 0] > projected[1, 1] and projected[0, 0] > projected[2, 2]:
        s = math.sqrt(1.0 + projected[0, 0] - projected[1, 1] - projected[2, 2]) * 2.0
        w = (projected[2, 1] - projected[1, 2]) / s
        x = 0.25 * s
        y = (projected[0, 1] + projected[1, 0]) / s
        z = (projected[0, 2] + projected[2, 0]) / s
    elif projected[1, 1] > projected[2, 2]:
        s = math.sqrt(1.0 + projected[1, 1] - projected[0, 0] - projected[2, 2]) * 2.0
        w = (projected[0, 2] - projected[2, 0]) / s
        x = (projected[0, 1] + projected[1, 0]) / s
        y = 0.25 * s
        z = (projected[1, 2] + projected[2, 1]) / s
    else:
        s = math.sqrt(1.0 + projected[2, 2] - projected[0, 0] - projected[1, 1]) * 2.0
        w = (projected[1, 0] - projected[0, 1]) / s
        x = (projected[0, 2] + projected[2, 0]) / s
        y = (projected[1, 2] + projected[2, 1]) / s
        z = 0.25 * s

    quat = np.array([w, x, y, z], dtype=float)
    quat /= max(float(np.linalg.norm(quat)), 1e-12)
    if quat[0] < 0.0:
        quat *= -1.0
    return [float(v) for v in quat.tolist()]


def mesh_path_for_mujoco(stl_path: Path) -> Path:
    """MuJoCo on Windows cannot open mesh files whose paths contain non-ASCII characters."""
    resolved = stl_path.resolve()
    if resolved.as_posix().isascii():
        return resolved

    WORKPIECE_MESH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(resolved.as_posix().encode("utf-8")).hexdigest()[:16]
    cached = WORKPIECE_MESH_CACHE_DIR / f"{digest}.stl"
    if not cached.is_file() or cached.stat().st_mtime < resolved.stat().st_mtime:
        _write_mujoco_safe_stl(resolved, cached)
    return cached.resolve()


def _write_mujoco_safe_stl(source: Path, target: Path) -> None:
    try:
        import pyvista as pv

        mesh = pv.read(str(source)).triangulate()
        mesh.save(str(target), binary=True)
        if target.is_file() and target.stat().st_size > 84:
            return
    except Exception:
        pass
    shutil.copy2(source, target)


def _load_collision_proxy_if_available(stl_path: Path):
    proxy_path = default_proxy_path_for_stl(stl_path)
    if not proxy_path.is_file():
        return None
    return load_workpiece_collision_proxy(proxy_path)


def _append_proxy_geom(body: ET.Element, part: WorkpieceCollisionPart) -> None:
    geom = ET.SubElement(body, "geom")
    geom.set("name", f"registered_workpiece_collision_{_safe_xml_name(part.name)}")
    geom.set("type", part.geom_type)
    geom.set("pos", _format_float_triplet(list(part.pos_m)))
    geom.set("quat", _format_float_triplet(list(part.quat_wxyz), expected=4))
    geom.set("size", _format_float_triplet(list(part.size_m)))
    geom.set("rgba", "1 0.65 0 0.12")
    geom.set("group", "3")
    geom.set("contype", "1")
    geom.set("conaffinity", "1")


def _safe_xml_name(value: str) -> str:
    cleaned = []
    for char in value:
        if char.isalnum() or char == "_":
            cleaned.append(char)
        else:
            cleaned.append("_")
    name = "".join(cleaned).strip("_")
    return name or "part"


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
