"""碰撞检测与障碍物管理模块。

使用 MuJoCo 内置碰撞引擎（功能等同于 FCL）进行碰撞检测，
支持动态添加/移除障碍物并重建仿真模型。
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
import mujoco


@dataclass
class Obstacle:
    """障碍物描述"""

    name: str
    position: np.ndarray
    size: np.ndarray
    shape: str = "box"
    color: np.ndarray = field(
        default_factory=lambda: np.array([1.0, 0.25, 0.2, 1.0])
    )


class CollisionManager:
    """碰撞检测与障碍物管理器。

    维护一个独立的 *规划模型* 用于碰撞查询，并可生成包含障碍物的
    仿真 XML 供主仿真核心加载。
    """

    def __init__(self, model_path: Path, model_config: dict) -> None:
        self.model_path = Path(model_path)
        self.model_config = model_config
        self.obstacles: List[Obstacle] = []
        self._counter = 0

        self.num_joints: int = model_config.get("joints", 6)
        self.qpos_offset: int = model_config.get("qpos_offset", 0)

        self._plan_model: Optional[mujoco.MjModel] = None
        self._plan_data: Optional[mujoco.MjData] = None
        self._rebuild()

    # ------------------------------------------------------------------
    # 障碍物管理
    # ------------------------------------------------------------------

    def add_obstacle(
        self,
        position,
        size,
        shape: str = "box",
        color=None,
    ) -> Obstacle:
        name = f"obstacle_{self._counter}"
        self._counter += 1
        obs = Obstacle(
            name=name,
            position=np.asarray(position, dtype=float),
            size=np.asarray(size, dtype=float),
            shape=shape,
            color=np.asarray(
                color if color is not None else [1.0, 0.25, 0.2, 1.0],
                dtype=float,
            ),
        )
        self.obstacles.append(obs)
        self._rebuild()
        return obs

    def remove_obstacle(self, index: int) -> None:
        if 0 <= index < len(self.obstacles):
            self.obstacles.pop(index)
            self._rebuild()

    def clear_obstacles(self) -> None:
        self.obstacles.clear()
        self._rebuild()

    # ------------------------------------------------------------------
    # XML 生成
    # ------------------------------------------------------------------

    def _build_xml_with_obstacles(self) -> str:
        tree = ET.parse(str(self.model_path))
        root = tree.getroot()
        worldbody = root.find("worldbody")
        if worldbody is None:
            worldbody = ET.SubElement(root, "worldbody")

        for obs in self.obstacles:
            body = ET.SubElement(
                worldbody,
                "body",
                {
                    "name": obs.name,
                    "pos": " ".join(f"{v:.4f}" for v in obs.position),
                },
            )
            # group="2" 与 Menagerie 机械臂的 visual geom 同组，确保默认 MjvOption 下可见；
            # 同时保留 contype/conaffinity 参与碰撞检测。
            ET.SubElement(
                body,
                "geom",
                {
                    "name": f"g_{obs.name}",
                    "type": obs.shape,
                    "size": " ".join(f"{v:.4f}" for v in obs.size),
                    "rgba": " ".join(f"{c:.3f}" for c in obs.color),
                    "group": "2",
                    "contype": "1",
                    "conaffinity": "1",
                },
            )
        return ET.tostring(root, encoding="unicode")

    # ------------------------------------------------------------------
    # 模型构建
    # ------------------------------------------------------------------

    def _rebuild(self) -> None:
        xml_str = self._build_xml_with_obstacles()
        temp = self.model_path.parent / "_plan_temp.xml"
        try:
            temp.write_text(xml_str, encoding="utf-8")
            self._plan_model = mujoco.MjModel.from_xml_path(str(temp))
            self._plan_data = mujoco.MjData(self._plan_model)
        finally:
            if temp.exists():
                temp.unlink()

    def build_sim_xml_path(self) -> Path:
        """返回包含障碍物的仿真 XML 路径，无障碍物时返回原始路径。"""
        if not self.obstacles:
            return self.model_path
        xml_str = self._build_xml_with_obstacles()
        dest = self.model_path.parent / "_sim_with_obstacles.xml"
        dest.write_text(xml_str, encoding="utf-8")
        return dest

    # ------------------------------------------------------------------
    # 碰撞查询
    # ------------------------------------------------------------------

    def check_collision(self, joint_angles: np.ndarray) -> bool:
        """检查给定关节角度是否与障碍物碰撞。"""
        if self._plan_model is None:
            return False
        mujoco.mj_resetData(self._plan_model, self._plan_data)
        off = self.qpos_offset
        n = min(self.num_joints, len(joint_angles))
        self._plan_data.qpos[off : off + n] = joint_angles[:n]
        mujoco.mj_forward(self._plan_model, self._plan_data)

        if not self.obstacles:
            return self._plan_data.ncon > 0

        obs_geom_names = {f"g_{o.name}" for o in self.obstacles}
        for i in range(self._plan_data.ncon):
            c = self._plan_data.contact[i]
            g1 = (
                mujoco.mj_id2name(
                    self._plan_model, mujoco.mjtObj.mjOBJ_GEOM, c.geom1
                )
                or ""
            )
            g2 = (
                mujoco.mj_id2name(
                    self._plan_model, mujoco.mjtObj.mjOBJ_GEOM, c.geom2
                )
                or ""
            )
            if g1 in obs_geom_names or g2 in obs_geom_names:
                return True
        return False

    def check_full_collision(
        self, joint_angles: np.ndarray
    ) -> Tuple[bool, int, List[Tuple[str, str]]]:
        """完整碰撞检测，返回 (是否碰撞, 接触点数, 碰撞对列表)。"""
        if self._plan_model is None:
            return False, 0, []
        mujoco.mj_resetData(self._plan_model, self._plan_data)
        off = self.qpos_offset
        n = min(self.num_joints, len(joint_angles))
        self._plan_data.qpos[off : off + n] = joint_angles[:n]
        mujoco.mj_forward(self._plan_model, self._plan_data)

        pairs: List[Tuple[str, str]] = []
        for i in range(self._plan_data.ncon):
            c = self._plan_data.contact[i]
            g1 = (
                mujoco.mj_id2name(
                    self._plan_model, mujoco.mjtObj.mjOBJ_GEOM, c.geom1
                )
                or f"geom{c.geom1}"
            )
            g2 = (
                mujoco.mj_id2name(
                    self._plan_model, mujoco.mjtObj.mjOBJ_GEOM, c.geom2
                )
                or f"geom{c.geom2}"
            )
            pairs.append((g1, g2))
        return len(pairs) > 0, len(pairs), pairs

    # ------------------------------------------------------------------
    # 运动学辅助
    # ------------------------------------------------------------------

    def get_joint_limits(self) -> np.ndarray:
        if self._plan_model is None:
            return np.tile([-3.14, 3.14], (self.num_joints, 1))
        limits = []
        for i in range(self.num_joints):
            jnt_id = (
                self._plan_model.dof_jntid[self.qpos_offset + i]
                if self.qpos_offset > 0
                else i
            )
            limits.append(self._plan_model.jnt_range[jnt_id].copy())
        return np.array(limits)

    def get_ee_position(self, joint_angles: np.ndarray) -> Optional[np.ndarray]:
        """获取给定关节角度下末端执行器位置。"""
        if self._plan_model is None:
            return None
        mujoco.mj_resetData(self._plan_model, self._plan_data)
        off = self.qpos_offset
        n = min(self.num_joints, len(joint_angles))
        self._plan_data.qpos[off : off + n] = joint_angles[:n]
        mujoco.mj_forward(self._plan_model, self._plan_data)

        site_id = mujoco.mj_name2id(
            self._plan_model, mujoco.mjtObj.mjOBJ_SITE, "attachment_site"
        )
        if site_id >= 0:
            return self._plan_data.site_xpos[site_id].copy()
        # 回退：取最后一个 body 的位置
        return self._plan_data.xpos[-1].copy()
