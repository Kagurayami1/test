from __future__ import annotations

import mujoco

from moveit_gui.paths import default_model_xml


def build_model(*, with_obstacle: bool = True) -> mujoco.MjModel:
    """从 UR5e MJCF 编译模型；可选在工作空间中加入长方体障碍。"""
    path = default_model_xml()
    spec = mujoco.MjSpec.from_file(path)
    spec.visual.global_.offwidth = 4096
    spec.visual.global_.offheight = 4096
    if with_obstacle:
        b = spec.worldbody.add_body(
            name="planning_obstacle",
            pos=[0.45, 0.12, 0.38],
        )
        b.add_geom(
            name="obstacle_box",
            type=mujoco.mjtGeom.mjGEOM_BOX,
            size=[0.07, 0.07, 0.11],
            rgba=[0.85, 0.25, 0.2, 0.55],
        )
    return spec.compile()
