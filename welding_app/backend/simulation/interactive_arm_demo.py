"""交互式机械臂仿真演示程序。

核心功能：
    1. 自动检测并安装运行所需依赖（参见 dependency_manager）。
    2. 使用 MuJoCo 对三关节机械臂进行动力学仿真。
    3. 基于 GLFW + OpenGL 构建交互式 GUI，实时渲染 3D 姿态。
    4. 提供按钮、滑块与键盘三种交互方式，包含两套预设动作场景。
"""

from __future__ import annotations

import argparse
import io
import math
import shutil
import sys
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from .dependency_manager import ensure_dependencies

import numpy as np

import glfw
import mujoco
from mujoco import mjtFontScale, mjtGridPos, mjtMouse, mjtCatBit
from OpenGL.GL import (
    GL_BLEND,
    GL_DEPTH_TEST,
    GL_LINES,
    GL_MODELVIEW,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_PROJECTION,
    GL_QUADS,
    GL_SRC_ALPHA,
    glBegin,
    glBlendFunc,
    glColor4f,
    glDisable,
    glEnable,
    glEnd,
    glLineWidth,
    glLoadIdentity,
    glMatrixMode,
    glOrtho,
    glVertex2f,
    glViewport,
)


NUM_JOINTS = 3
PANEL_WIDTH = 320


@dataclass
class ControlState:
    """保存用户交互产生的控制变量。"""

    manual_targets: np.ndarray
    home_targets: np.ndarray
    gait_scale: float = 1.0
    gait_max_scale: float = 1.0
    speed_scale: float = 1.0
    paused: bool = False


class ScenarioBase:
    """预设动作场景基类。"""

    name: str = ""
    description: str = ""

    def reset(self, data: mujoco.MjData, state: ControlState) -> None:  # noqa: D401
        """场景初始化，可按需覆写。"""

    def update(self, dt: float, state: ControlState, data: mujoco.MjData) -> np.ndarray:
        raise NotImplementedError


class ManualScenario(ScenarioBase):
    name = "Manual Control"
    description = "Adjust joints manually with keyboard."

    def update(self, dt: float, state: ControlState, data: mujoco.MjData) -> np.ndarray:
        return state.manual_targets.copy()


class TrajectoryScenario(ScenarioBase):
    name = "Trajectory Demo"
    description = "Follow a predefined trajectory."

    def __init__(self) -> None:
        self.time_acc: float = 0.0

    def reset(self, data: mujoco.MjData, state: ControlState) -> None:
        self.time_acc = 0.0

    def update(self, dt: float, state: ControlState, data: mujoco.MjData) -> np.ndarray:
        self.time_acc += dt * state.speed_scale
        t = self.time_acc
        num_joints = len(state.manual_targets)
        # 四足（12 DoF）: 基于 home 站立姿态生成保守步态，避免摔倒后乱动
        if num_joints == 12 and hasattr(state, "home_targets") and state.home_targets is not None:
            # 跌倒保护：机身高度过低时回到站立姿态
            base_height = float(data.qpos[2]) if data.qpos.size > 2 else 0.0
            # 0.25 对 go2/spot 都比较保守：避免倒地后四肢乱动
            if base_height < 0.25:
                return state.home_targets.copy()

            home = state.home_targets
            omega = 2.0 * math.pi * 0.6  # 更慢更稳

            # 步态幅度：可由 GUI 动态调整；这里做上限保护避免摔倒
            scale = float(getattr(state, "gait_scale", 1.0))
            max_scale = float(getattr(state, "gait_max_scale", 1.0))
            if scale < 0.0:
                scale = 0.0
            if scale > max_scale:
                scale = max_scale
            amp_abd = 0.04 * scale
            amp_hip = 0.18 * scale
            amp_knee = 0.25 * scale

            targets = home.copy()
            # 关节顺序按模型 keyframe: FL(0:3), FR(3:6), RL(6:9), RR(9:12)
            leg_phase = [0.0, math.pi, math.pi, 0.0]  # FL+RR 同相，FR+RL 反相
            for leg in range(4):
                p = leg_phase[leg]
                sp = math.sin(omega * t + p)
                # abduction 小幅摆动，hip/knee 对向变化形成抬脚/落脚
                i0 = leg * 3
                targets[i0 + 0] = home[i0 + 0] + amp_abd * sp
                targets[i0 + 1] = home[i0 + 1] + amp_hip * sp
                targets[i0 + 2] = home[i0 + 2] - amp_knee * sp
            return targets

        # 机械臂等：根据关节数生成轨迹目标
        targets = np.zeros(num_joints)
        for i in range(num_joints):
            freq = 0.5 + 0.2 * i
            amp = 0.5 - 0.05 * i
            offset = -0.3 + 0.1 * i
            targets[i] = offset + amp * math.sin(freq * t + i * math.pi / 4)
        return targets


class PickAndPlaceScenario(ScenarioBase):
    name = "Pick & Place"
    description = "Simulate pick and place motion."

    def __init__(self) -> None:
        self.keyframes = [
            np.array([0.0, -0.4, 0.5]),
            np.array([0.35, -1.1, 0.2]),
            np.array([0.1, -0.8, 0.7]),
            np.array([-0.3, -0.5, 0.4]),
            np.array([0.0, -0.4, 0.5]),
        ]
        self.durations = [1.2, 1.0, 1.1, 0.9, 0.6]
        self.cur_idx = 0
        self.timer = 0.0

    def reset(self, data: mujoco.MjData, state: ControlState) -> None:
        self.cur_idx = 0
        self.timer = 0.0
        # 根据关节数调整关键帧
        num_joints = len(state.manual_targets)
        self.keyframes = [
            np.zeros(num_joints),
            np.array([0.3] * num_joints),
            np.array([-0.3] * num_joints),
            np.array([0.0] * num_joints),
        ]
        self.durations = [1.2, 1.0, 1.1, 0.9]

    def update(self, dt: float, state: ControlState, data: mujoco.MjData) -> np.ndarray:
        self.timer += dt * state.speed_scale
        duration = self.durations[self.cur_idx]
        alpha = min(self.timer / duration, 1.0)
        start = self.keyframes[self.cur_idx]
        end = self.keyframes[(self.cur_idx + 1) % len(self.keyframes)]
        targets = (1 - alpha) * start + alpha * end
        if self.timer >= duration:
            self.cur_idx = (self.cur_idx + 1) % len(self.keyframes)
            self.timer = 0.0
        return targets


class PathExecutionScenario(ScenarioBase):
    """执行已规划的路径，通过平滑插值跟踪路点序列。"""

    name = "Path Execution"
    description = "Following planned path..."

    def __init__(self) -> None:
        self.path: list = []
        self.current_idx: int = 0
        self.interp_t: float = 0.0
        self.segment_duration: float = 0.4
        self.finished: bool = True

    def set_path(self, path: list) -> None:
        self.path = [p.copy() for p in path]
        self.current_idx = 0
        self.interp_t = 0.0
        self.finished = len(path) < 2

    def reset(self, data, state: ControlState) -> None:
        self.current_idx = 0
        self.interp_t = 0.0
        if self.path:
            self.finished = False

    def update(self, dt: float, state: ControlState, data) -> np.ndarray:
        if not self.path or self.finished:
            return state.manual_targets.copy()
        if self.current_idx >= len(self.path) - 1:
            self.finished = True
            state.manual_targets = self.path[-1].copy()
            return self.path[-1].copy()

        self.interp_t += dt * state.speed_scale
        alpha = min(self.interp_t / self.segment_duration, 1.0)
        s = 3 * alpha ** 2 - 2 * alpha ** 3  # cubic ease

        start = self.path[self.current_idx]
        end = self.path[self.current_idx + 1]
        targets = (1 - s) * start + s * end

        if alpha >= 1.0:
            self.current_idx += 1
            self.interp_t = 0.0
        return targets


class ArmSimulationCore:
    """封装仿真逻辑、控制器与场景管理。"""

    def __init__(self, model_path: Path, model_config: dict = None) -> None:
        self.model = mujoco.MjModel.from_xml_path(str(model_path))
        self.data = mujoco.MjData(self.model)
        self.model_config = model_config or {}
        self.num_joints = self.model_config.get("joints", 3)
        self.qpos_offset = self.model_config.get("qpos_offset", 0)
        self.qvel_offset = self.model_config.get("qvel_offset", 0)
        self.position_actuators = self.model_config.get("position_actuators", False)
        self.gait_scale = float(self.model_config.get("gait_scale", 1.0))
        self.gait_max_scale = float(self.model_config.get("gait_max_scale", 1.0))
        # 四足等带 freejoint 的模型：用 keyframe "home" 重置为站立姿态
        if self.model.nkey > 0:
            mujoco.mj_resetDataKeyframe(self.model, self.data, 0)
        joint_qpos = self.data.qpos[self.qpos_offset : self.qpos_offset + self.num_joints].copy()
        self.control_state = ControlState(
            manual_targets=joint_qpos.copy(),
            home_targets=joint_qpos.copy(),
            gait_scale=self.gait_scale,
            gait_max_scale=self.gait_max_scale,
        )
        # 关节限位：机械臂用前 num_joints 个关节；四足用 free joint 之后的 dof 对应关节
        if self.qpos_offset > 0 and self.model.nv >= self.qvel_offset + self.num_joints:
            self.joint_limits = np.array(
                [
                    self.model.jnt_range[self.model.dof_jntid[self.qvel_offset + i]]
                    for i in range(self.num_joints)
                ]
            )
        else:
            self.joint_limits = self.model.jnt_range[: self.num_joints].copy()
        self.path_scenario = PathExecutionScenario()
        self.scenarios: Dict[str, ScenarioBase] = {
            "manual": ManualScenario(),
            "trajectory": TrajectoryScenario(),
            "pick": PickAndPlaceScenario(),
            "path": self.path_scenario,
        }
        self.active_name = "manual"
        self.active_scenario = self.scenarios[self.active_name]
        self.active_scenario.reset(self.data, self.control_state)
        base_kp = 120.0
        base_kd = 15.0
        self.kp = np.full(self.num_joints, base_kp)
        self.kd = np.full(self.num_joints, base_kd)
        self.mirror_real_robot: bool = False
        self._mirror_joint_targets: np.ndarray | None = None

    def reset(self) -> None:
        if self.model.nkey > 0:
            mujoco.mj_resetDataKeyframe(self.model, self.data, 0)
        else:
            mujoco.mj_resetData(self.model, self.data)
        joint_qpos = self.data.qpos[self.qpos_offset : self.qpos_offset + self.num_joints].copy()
        self.control_state.manual_targets = joint_qpos.copy()
        self.control_state.home_targets = joint_qpos.copy()
        self.control_state.gait_scale = self.gait_scale
        self.active_scenario.reset(self.data, self.control_state)

    @staticmethod
    def _mirror_equivalent_joint_angle(q: float, lo: float, hi: float, q_ref: float) -> float:
        """把实机关节角映射到 MuJoCo 关节范围内与 ``q_ref`` 最接近的等价角（差 2π 视为同姿）。"""
        span = hi - lo
        if span >= 2.0 * math.pi * 0.92:
            best: float | None = None
            best_delta = 1e9
            for k in range(-12, 13):
                c = q + k * 2.0 * math.pi
                if c < lo - 1e-6 or c > hi + 1e-6:
                    continue
                delta = math.atan2(math.sin(c - q_ref), math.cos(c - q_ref))
                ad = abs(delta)
                if ad < best_delta - 1e-12:
                    best_delta = ad
                    best = c
            if best is not None:
                return best
        return float(np.clip(q, lo, hi))

    def apply_mirror_joint_targets(self, radians: Sequence[float]) -> None:
        """主线程填入实机关节角（弧度），并映射到当前 MuJoCo 关节范围。"""
        arr = np.asarray(radians, dtype=np.float64).ravel()
        n = min(int(arr.size), self.num_joints)
        if n <= 0:
            return
        off = self.qpos_offset
        current = self.data.qpos[off : off + self.num_joints]
        clipped = self.control_state.manual_targets.copy()
        for i in range(n):
            lo, hi = float(self.joint_limits[i, 0]), float(self.joint_limits[i, 1])
            q_raw = float(arr[i])
            q_ref = float(current[i]) if i < len(current) else 0.0
            clipped[i] = self._mirror_equivalent_joint_angle(q_raw, lo, hi, q_ref)
        self._mirror_joint_targets = clipped

    def apply_mirror_joint_pose_direct(self, radians: Sequence[float]) -> None:
        """实机关节同步专用：直接写入 qpos，避免 actuator/PD 跟随造成显示延迟。"""
        self.apply_mirror_joint_targets(radians)
        if self._mirror_joint_targets is None:
            return
        targets = np.asarray(self._mirror_joint_targets, dtype=np.float64).copy()
        off = self.qpos_offset
        v0 = self.qvel_offset
        self.control_state.manual_targets[:] = targets
        self.data.qpos[off : off + self.num_joints] = targets
        self.data.qvel[v0 : v0 + self.num_joints] = 0.0
        if self.position_actuators:
            self.data.ctrl[: self.num_joints] = targets
        else:
            self.data.ctrl[: self.num_joints] = 0.0
        try:
            self.set_scenario("manual")
        except ValueError:
            pass
        mujoco.mj_forward(self.model, self.data)

    def apply_simulation_joint_targets_radians(self, radians: Sequence[float]) -> None:
        """立即将仿真机械臂设为目标关节角（弧度），切换为 manual 并 mj_forward（不依赖实机镜像）。"""
        self.apply_mirror_joint_targets(radians)
        targets = np.asarray(self._mirror_joint_targets, dtype=np.float64).copy()
        off = self.qpos_offset
        self.control_state.manual_targets[:] = targets
        self.data.qpos[off : off + self.num_joints] = targets
        if self.position_actuators:
            self.data.ctrl[: self.num_joints] = targets
        nv_slice = slice(self.qvel_offset, self.qvel_offset + self.num_joints)
        self.data.qvel[nv_slice] = 0.0
        self.set_scenario("manual")
        mujoco.mj_forward(self.model, self.data)

    def set_scenario(self, name: str) -> None:
        if name not in self.scenarios:
            raise ValueError(f"未知场景: {name}")
        self.active_name = name
        self.active_scenario = self.scenarios[name]
        self.active_scenario.reset(self.data, self.control_state)

    def nudge_joint(self, joint_idx: int, direction: float) -> None:
        if joint_idx >= self.num_joints:
            return
        step = math.radians(4.0) * self.control_state.speed_scale
        lo, hi = self.joint_limits[joint_idx]
        self.control_state.manual_targets[joint_idx] = np.clip(
            self.control_state.manual_targets[joint_idx] + step * direction,
            lo,
            hi,
        )

    def compute_pd_torque(self, desired: np.ndarray) -> np.ndarray:
        pos = self.data.qpos[self.qpos_offset : self.qpos_offset + self.num_joints]
        vel = self.data.qvel[self.qvel_offset : self.qvel_offset + self.num_joints]
        error = desired - pos
        return self.kp * error - self.kd * vel

    def step(self, substeps: int = 1) -> None:
        for _ in range(substeps):
            if not self.control_state.paused:
                if self.mirror_real_robot and self._mirror_joint_targets is not None:
                    desired = self._mirror_joint_targets
                    self.control_state.manual_targets[:] = desired
                    off = self.qpos_offset
                    v0 = self.qvel_offset
                    self.data.qpos[off : off + self.num_joints] = desired
                    self.data.qvel[v0 : v0 + self.num_joints] = 0.0
                    if self.position_actuators:
                        self.data.ctrl[: self.num_joints] = desired
                    else:
                        self.data.ctrl[: self.num_joints] = 0.0
                    mujoco.mj_forward(self.model, self.data)
                    continue
                else:
                    desired = self.active_scenario.update(
                        self.model.opt.timestep, self.control_state, self.data
                    )
                # 已规划轨迹（path）做运动学回放：直接写 qpos，避免位置伺服在重力下
                # 产生稳态下垂误差，导致焊枪末端偏离规划轨迹（焊缝）。
                if self.active_name == "path":
                    off = self.qpos_offset
                    v0 = self.qvel_offset
                    self.data.qpos[off : off + self.num_joints] = desired
                    self.data.qvel[v0 : v0 + self.num_joints] = 0.0
                    self.control_state.manual_targets[:] = desired
                    if self.position_actuators:
                        self.data.ctrl[: self.num_joints] = desired
                    mujoco.mj_forward(self.model, self.data)
                    continue
                if self.position_actuators:
                    self.data.ctrl[: self.num_joints] = desired
                else:
                    self.data.ctrl[: self.num_joints] = self.compute_pd_torque(desired)
                mujoco.mj_step(self.model, self.data)
                # 四足等带 freejoint 的模型：跌倒时立即复位到 home keyframe，避免倒地乱动
                if self.qpos_offset > 0 and self.model.nkey > 0 and self.data.qpos.size > 2:
                    if float(self.data.qpos[2]) < 0.25:
                        mujoco.mj_resetDataKeyframe(self.model, self.data, 0)
                        joint_qpos = self.data.qpos[
                            self.qpos_offset : self.qpos_offset + self.num_joints
                        ].copy()
                        self.control_state.manual_targets = joint_qpos.copy()
                        self.control_state.home_targets = joint_qpos.copy()
            else:
                # 暂停时不 mj_step：否则 ctrl 仍为上一次的力矩，会把 IK/拖拽改过的 qpos 拉回
                if self.mirror_real_robot and self._mirror_joint_targets is not None:
                    desired = self._mirror_joint_targets
                    self.control_state.manual_targets[:] = desired
                    off = self.qpos_offset
                    self.data.qpos[off : off + self.num_joints] = desired
                    if self.position_actuators:
                        self.data.ctrl[: self.num_joints] = desired
                mujoco.mj_forward(self.model, self.data)


@dataclass
class UIRect:
    x: float
    y: float
    width: float
    height: float

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px <= self.x + self.width and self.y <= py <= self.y + self.height


@dataclass
class UIButton:
    label: str
    scenario_name: str
    bounds: UIRect


@dataclass
class ModelButton:
    label: str
    model_key: str
    bounds: UIRect


# 模型切换回调类型
ModelSwitchCallback = callable


class ControlPanel:
    """负责绘制右侧控制面板并处理交互。"""

    def __init__(self, core: ArmSimulationCore, model_switch_callback: ModelSwitchCallback = None) -> None:
        self.core = core
        self.model_switch_callback = model_switch_callback
        self.panel_width = PANEL_WIDTH
        self.slider_bounds = UIRect(15, 160, self.panel_width - 30, 22)
        self.slider_drag = False
        self.buttons: List[UIButton] = []
        self.model_buttons: List[ModelButton] = []
        self.panel_rect: Tuple[int, int, int, int] = (0, 0, PANEL_WIDTH, 600)
        self._build_buttons()
        self._build_model_buttons()

    def _build_buttons(self) -> None:
        button_height = 40
        spacing = 8
        top = 680
        labels = [
            ("Manual Control", "manual"),
            ("Trajectory Demo", "trajectory"),
            ("Pick & Place", "pick"),
        ]
        self.buttons = []
        for idx, (label, name) in enumerate(labels):
            y = top - idx * (button_height + spacing)
            bounds = UIRect(15, y, self.panel_width - 30, button_height)
            self.buttons.append(UIButton(label=label, scenario_name=name, bounds=bounds))

    def _build_model_buttons(self) -> None:
        button_height = 30
        spacing = 5
        start_y = 520
        self.model_buttons = []
        model_keys = list(AVAILABLE_MODELS.keys())
        for idx, key in enumerate(model_keys):
            model_info = AVAILABLE_MODELS[key]
            label = model_info.get("name", key)
            y = start_y - idx * (button_height + spacing)
            bounds = UIRect(15, y, self.panel_width - 30, button_height)
            self.model_buttons.append(ModelButton(label=label, model_key=key, bounds=bounds))

    def set_panel_rect(self, rect: Tuple[int, int, int, int]) -> None:
        self.panel_rect = rect

    @staticmethod
    def _speed_from_slider(value: float) -> float:
        return 0.3 + value * 2.4

    @staticmethod
    def _slider_from_speed(speed: float) -> float:
        return max(0.0, min(1.0, (speed - 0.3) / 2.4))

    def sync_speed_to_slider(self) -> None:
        value = self._slider_from_speed(self.core.control_state.speed_scale)
        self.slider_value = value

    def ensure_slider_value(self) -> None:
        if not hasattr(self, "slider_value"):
            self.slider_value = self._slider_from_speed(self.core.control_state.speed_scale)

    def handle_mouse(self, local_x: float, local_y: float, pressed: bool) -> bool:
        """处理鼠标点击，local_* 以面板左下角为原点。"""

        self.ensure_slider_value()
        if not (0 <= local_x <= self.panel_width and 0 <= local_y <= self.panel_rect[3]):
            self.slider_drag = False
            return False

        if pressed:
            # 先判断场景按钮
            for button in self.buttons:
                if button.bounds.contains(local_x, local_y):
                    self.core.set_scenario(button.scenario_name)
                    return True
            # 再判断模型按钮
            for model_btn in self.model_buttons:
                if model_btn.bounds.contains(local_x, local_y):
                    if self.model_switch_callback:
                        self.model_switch_callback(model_btn.model_key)
                    return True
            # 最后判断滑块
            if self.slider_bounds.contains(local_x, local_y):
                self.slider_drag = True
                self._update_slider(local_x)
                return True
        else:
            self.slider_drag = False
        return self.slider_drag

    def handle_cursor(self, local_x: float) -> None:
        if self.slider_drag:
            self._update_slider(local_x)

    def _update_slider(self, local_x: float) -> None:
        slider = self.slider_bounds
        ratio = (local_x - slider.x) / max(slider.width, 1e-6)
        self.slider_value = max(0.0, min(1.0, ratio))
        self.core.control_state.speed_scale = self._speed_from_slider(self.slider_value)

    def draw(self, context: mujoco.MjrContext, stats_lines: List[str]) -> None:
        self.ensure_slider_value()
        x, y, width, height = self.panel_rect
        glViewport(x, y, width, height)
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glOrtho(0, width, 0, height, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

        def draw_rect(rect: UIRect, color: Tuple[float, float, float, float]) -> None:
            glColor4f(*color)
            glBegin(GL_QUADS)
            glVertex2f(rect.x, rect.y)
            glVertex2f(rect.x + rect.width, rect.y)
            glVertex2f(rect.x + rect.width, rect.y + rect.height)
            glVertex2f(rect.x, rect.y + rect.height)
            glEnd()

        # 背景
        draw_rect(UIRect(0, 0, width, height), (0.08, 0.08, 0.1, 0.92))

        # 标题条
        draw_rect(UIRect(0, height - 80, width, 80), (0.15, 0.2, 0.35, 0.95))

        # 场景按钮
        for button in self.buttons:
            active = button.scenario_name == self.core.active_name
            color = (0.2, 0.45, 0.7, 0.9) if active else (0.18, 0.18, 0.22, 0.85)
            draw_rect(button.bounds, color)
            glColor4f(1, 1, 1, 1)
            glLineWidth(1.2)
            glBegin(GL_LINES)
            glVertex2f(button.bounds.x, button.bounds.y)
            glVertex2f(button.bounds.x + button.bounds.width, button.bounds.y)
            glVertex2f(
                button.bounds.x + button.bounds.width,
                button.bounds.y + button.bounds.height,
            )
            glVertex2f(button.bounds.x, button.bounds.y + button.bounds.height)
            glEnd()

        # 模型按钮区域标题
        model_section_y = 540
        draw_rect(UIRect(10, model_section_y, width - 20, 25), (0.12, 0.15, 0.25, 0.9))

        # 模型按钮
        current_model_key = getattr(self.core, 'model_key', 'ur5e')
        for model_btn in self.model_buttons:
            active = model_btn.model_key == current_model_key
            if active:
                color = (0.3, 0.55, 0.3, 0.9)  # 绿色表示当前选中
            else:
                color = (0.15, 0.15, 0.18, 0.85)
            draw_rect(model_btn.bounds, color)
            glColor4f(1, 1, 1, 1)
            glLineWidth(1.0)
            glBegin(GL_LINES)
            glVertex2f(model_btn.bounds.x, model_btn.bounds.y)
            glVertex2f(model_btn.bounds.x + model_btn.bounds.width, model_btn.bounds.y)
            glVertex2f(
                model_btn.bounds.x + model_btn.bounds.width,
                model_btn.bounds.y + model_btn.bounds.height,
            )
            glVertex2f(model_btn.bounds.x, model_btn.bounds.y + model_btn.bounds.height)
            glEnd()

        # 速度滑块基座与指示器
        draw_rect(self.slider_bounds, (0.2, 0.2, 0.25, 0.8))
        slider_indicator = UIRect(
            self.slider_bounds.x + self.slider_value * self.slider_bounds.width - 6,
            self.slider_bounds.y - 8,
            12,
            self.slider_bounds.height + 16,
        )
        draw_rect(slider_indicator, (0.9, 0.6, 0.2, 0.9))

        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)

        # 文本内容使用 mjr_overlay 绘制，保证清晰度
        rect = mujoco.MjrRect(x + 10, y, width - 20, height - 10)
        current_model_name = AVAILABLE_MODELS.get(getattr(self.core, 'model_key', 'ur5e'), {}).get('name', 'Unknown')
        
        # 构建操作提示文本
        controls_text = """[ Controls ]
Mouse: L-Rotate R-Zoom M-Pan
Keys: 1-6 Adjust joints
      Q-T Switch models
      F1-F3 Switch scenes
      Space Pause  R Reset"""
        
        overlay_lines = [
            f"Scene: {self.core.scenarios[self.core.active_name].name}",
            self.core.scenarios[self.core.active_name].description,
            f"Speed: {self.core.control_state.speed_scale:.2f}x",
            "",
            "[ Model Selection ]",
            f"Current: {current_model_name}",
            "",
        ] + stats_lines + [
            "",
            controls_text,
        ]
        mujoco.mjr_overlay(
            mjtFontScale.mjFONTSCALE_150,
            mjtGridPos.mjGRID_TOPLEFT,
            rect,
            "\n".join(overlay_lines),
            "",
            context,
        )


class ArmSimApp:
    """集成窗口、渲染和交互的主程序。"""

    def __init__(self, model_path: Path, model_config: dict = None, model_key: str = "ur5e") -> None:
        if not glfw.init():
            raise RuntimeError("无法初始化 GLFW")
        self.model_config = model_config or {"name": "Unknown", "joints": 6}
        self.model_key = model_key
        self.asset_root = Path(__file__).parent / "assets"
        self.core = ArmSimulationCore(model_path, self.model_config)
        self.core.model_key = model_key  # 保存当前模型键
        window_title = f"MuJoCo Robot Demo - {self.model_config.get('name', 'Unknown')}"
        self.window = glfw.create_window(1280, 800, window_title, None, None)
        if not self.window:
            glfw.terminate()
            raise RuntimeError("创建窗口失败")
        glfw.make_context_current(self.window)
        glfw.swap_interval(1)  # vsync，保障稳定帧率

        self.scene = mujoco.MjvScene(self.core.model, maxgeom=2000)
        self.context = mujoco.MjrContext(self.core.model, mujoco.mjtFontScale.mjFONTSCALE_150)
        self.camera = mujoco.MjvCamera()
        mujoco.mjv_defaultFreeCamera(self.core.model, self.camera)
        
        # 根据模型类型调整相机参数
        if model_key in ["go2", "spot"]:
            # 四足机器人：调整相机使其居中显示
            self.camera.distance = 3.5  # 增加距离以看到全身
            self.camera.azimuth = 90    # 正面视角
            self.camera.elevation = -15 # 稍微俯视
            # 调整相机目标点，使机器狗居中
            self.camera.lookat[0] = 0.0
            self.camera.lookat[1] = 0.0
            self.camera.lookat[2] = 0.5  # 看向身体中心高度
        else:
            # 机械臂：使用默认视角
            self.camera.distance = 2.2
            self.camera.azimuth = 145
            self.camera.elevation = -20
        
        self.opt = mujoco.MjvOption()

        self.control_panel = ControlPanel(self.core, self._switch_model)
        self.window_width, self.window_height = glfw.get_window_size(self.window)

        self.left_pressed = False
        self.middle_pressed = False
        self.right_pressed = False
        self.last_cursor = (0.0, 0.0)
        self.fps = 60.0
        self.error_message = ""
        self.error_timer = 0.0

        glfw.set_window_user_pointer(self.window, self)
        glfw.set_framebuffer_size_callback(self.window, self._framebuffer_cb)
        glfw.set_window_size_callback(self.window, self._window_size_cb)
        glfw.set_cursor_pos_callback(self.window, self._cursor_cb)
        glfw.set_mouse_button_callback(self.window, self._mouse_button_cb)
        glfw.set_key_callback(self.window, self._key_cb)

    def _switch_model(self, new_model_key: str) -> None:
        """切换到新模型"""
        if new_model_key == self.model_key:
            return
        
        try:
            new_config = AVAILABLE_MODELS.get(new_model_key)
            if not new_config:
                self.error_message = f"Unknown model: {new_model_key}"
                self.error_timer = 3.0
                return
            
            new_path = self.asset_root / new_config["xml_file"]
            if not new_path.exists():
                self.error_message = f"Model file not found: {new_config['xml_file']}"
                self.error_timer = 3.0
                return
            
            # 创建新的仿真核心
            new_core = ArmSimulationCore(new_path, new_config)
            new_core.model_key = new_model_key
            
            # 更新窗口标题
            glfw.set_window_title(self.window, f"MuJoCo Robot Demo - {new_config.get('name', 'Unknown')}")
            
            # 更新场景和上下文
            self.scene = mujoco.MjvScene(new_core.model, maxgeom=2000)
            self.context = mujoco.MjrContext(new_core.model, mujoco.mjtFontScale.mjFONTSCALE_150)
            
            # 重置相机，根据模型类型调整参数
            mujoco.mjv_defaultFreeCamera(new_core.model, self.camera)
            if new_model_key in ["go2", "spot"]:
                # 四足机器人：调整相机使其居中显示
                self.camera.distance = 3.5
                self.camera.azimuth = 90
                self.camera.elevation = -15
                self.camera.lookat[0] = 0.0
                self.camera.lookat[1] = 0.0
                self.camera.lookat[2] = 0.5
            else:
                # 机械臂：使用默认视角
                self.camera.distance = 2.2
                self.camera.azimuth = 145
                self.camera.elevation = -20
            
            # 更新核心和面板
            self.core = new_core
            self.model_key = new_model_key
            self.model_config = new_config
            self.control_panel = ControlPanel(self.core, self._switch_model)
            
        except Exception as e:
            self.error_message = f"Model switch failed: {str(e)}"
            self.error_timer = 3.0

    # GLFW 回调的静态代理
    @staticmethod
    def _get_app(window) -> "ArmSimApp":
        return glfw.get_window_user_pointer(window)

    @staticmethod
    def _framebuffer_cb(window, width, height) -> None:
        app = ArmSimApp._get_app(window)
        mujoco.mjr_resizeOffscreen(width, height, app.context)

    @staticmethod
    def _window_size_cb(window, width, height) -> None:
        app = ArmSimApp._get_app(window)
        app.window_width, app.window_height = width, height

    @staticmethod
    def _cursor_cb(window, xpos, ypos) -> None:
        app = ArmSimApp._get_app(window)
        cursor_y = app.window_height - ypos
        app.last_cursor = (xpos, cursor_y)
        panel_x, panel_y, panel_w, _ = app._panel_rect()
        if xpos >= panel_x:
            local_x = xpos - panel_x
            local_y = cursor_y - panel_y
            app.control_panel.handle_cursor(local_x)
            return
        if app.left_pressed or app.right_pressed or app.middle_pressed:
            dx = xpos - app.last_cursor[0]
            dy = cursor_y - app.last_cursor[1]
            if app.left_pressed:
                action = mjtMouse.mjMOUSE_ROTATE_V
            elif app.right_pressed:
                action = mjtMouse.mjMOUSE_ZOOM
            else:
                action = mjtMouse.mjMOUSE_MOVE_H
            mujoco.mjv_moveCamera(app.core.model, action, dx / app.window_width, dy / app.window_height, app.scene, app.camera)

    @staticmethod
    def _mouse_button_cb(window, button, action, _mods) -> None:
        app = ArmSimApp._get_app(window)
        glfw.make_context_current(app.window)
        pressed = action == glfw.PRESS
        xpos, ypos = glfw.get_cursor_pos(window)
        cursor_y = app.window_height - ypos
        panel_x, panel_y, panel_w, panel_h = app._panel_rect()
        if xpos >= panel_x:
            local_x = xpos - panel_x
            local_y = cursor_y - panel_y
            if app.control_panel.handle_mouse(local_x, local_y, pressed):
                return
        if button == glfw.MOUSE_BUTTON_LEFT:
            app.left_pressed = pressed
        elif button == glfw.MOUSE_BUTTON_RIGHT:
            app.right_pressed = pressed
        elif button == glfw.MOUSE_BUTTON_MIDDLE:
            app.middle_pressed = pressed

    @staticmethod
    def _key_cb(window, key, _scancode, action, _mods) -> None:
        if action not in (glfw.PRESS, glfw.REPEAT):
            return
        app = ArmSimApp._get_app(window)
        core = app.core
        
        # Joint control keys (1-6)
        mapping = {
            glfw.KEY_1: (0, +1),
            glfw.KEY_2: (0, -1),
            glfw.KEY_3: (1, +1),
            glfw.KEY_4: (1, -1),
            glfw.KEY_5: (2, +1),
            glfw.KEY_6: (2, -1),
        }
        if key in mapping:
            idx, direction = mapping[key]
            core.nudge_joint(idx, direction)
            return
        
        # Model switching keys (M + number)
        model_keys = list(AVAILABLE_MODELS.keys())
        model_key_map = {
            glfw.KEY_Q: model_keys[0] if len(model_keys) > 0 else None,  # ur5e
            glfw.KEY_W: model_keys[1] if len(model_keys) > 1 else None,  # panda
            glfw.KEY_E: model_keys[2] if len(model_keys) > 2 else None,  # kuka
            glfw.KEY_R: model_keys[3] if len(model_keys) > 3 else None,  # go2
            glfw.KEY_T: model_keys[4] if len(model_keys) > 4 else None,  # spot
            glfw.KEY_Y: model_keys[5] if len(model_keys) > 5 else None,
        }
        if key in model_key_map and model_key_map[key]:
            app._switch_model(model_key_map[key])
            return
        
        # Other controls
        if key == glfw.KEY_R:
            core.reset()
        elif key == glfw.KEY_SPACE:
            core.control_state.paused = not core.control_state.paused
        elif key == glfw.KEY_F1:
            core.set_scenario("manual")
        elif key == glfw.KEY_F2:
            core.set_scenario("trajectory")
        elif key == glfw.KEY_F3:
            core.set_scenario("pick")
        elif key == glfw.KEY_EQUAL:
            core.control_state.speed_scale = min(core.control_state.speed_scale + 0.1, 2.7)
        elif key == glfw.KEY_MINUS:
            core.control_state.speed_scale = max(core.control_state.speed_scale - 0.1, 0.3)

    def _panel_rect(self) -> Tuple[int, int, int, int]:
        framebuffer_width, framebuffer_height = glfw.get_framebuffer_size(self.window)
        main_width = max(200, framebuffer_width - PANEL_WIDTH)
        panel_rect = (main_width, 0, min(PANEL_WIDTH, framebuffer_width), framebuffer_height)
        self.control_panel.set_panel_rect(panel_rect)
        return panel_rect

    def run(self) -> None:
        accumulator = 0.0
        timestep = self.core.model.opt.timestep
        last_time = time.perf_counter()
        while not glfw.window_should_close(self.window):
            now = time.perf_counter()
            dt = now - last_time
            last_time = now
            accumulator += dt
            glfw.poll_events()

            while accumulator >= timestep:
                self.core.step()
                accumulator -= timestep

            self._render(dt)

        glfw.destroy_window(self.window)
        glfw.terminate()

    def _render(self, dt: float) -> None:
        if dt > 0:
            self.fps = 0.9 * self.fps + 0.1 * (1.0 / dt)
        
        # 更新错误消息计时器
        if self.error_timer > 0:
            self.error_timer -= dt
            if self.error_timer <= 0:
                self.error_message = ""
        
        framebuffer_width, framebuffer_height = glfw.get_framebuffer_size(self.window)
        panel_x, panel_y, panel_w, panel_h = self._panel_rect()
        main_rect = mujoco.MjrRect(0, 0, panel_x, framebuffer_height)
        mujoco.mjv_updateScene(
            self.core.model,
            self.core.data,
            self.opt,
            None,
            self.camera,
            mjtCatBit.mjCAT_ALL,
            self.scene,
        )
        mujoco.mjr_render(main_rect, self.scene, self.context)

        stats_lines = self._build_stats_lines()
        self.control_panel.draw(self.context, stats_lines)

        # 显示错误消息（如果有）
        if self.error_message:
            error_rect = mujoco.MjrRect(50, framebuffer_height // 2, panel_x - 100, 60)
            mujoco.mjr_overlay(
                mjtFontScale.mjFONTSCALE_150,
                mjtGridPos.mjGRID_TOP,
                error_rect,
                self.error_message,
                "",
                self.context,
            )

        glfw.swap_buffers(self.window)

    def _build_stats_lines(self) -> List[str]:
        num_joints = self.core.num_joints
        qpos = self.core.data.qpos[:num_joints]
        qvel = self.core.data.qvel[:num_joints]
        ctrl = self.core.data.ctrl[:num_joints]
        lines = [f"Time: {self.core.data.time:6.3f}s", f"FPS: {self.fps:5.1f}"]
        for i in range(num_joints):
            lines.append(
                f"J{i+1}: {qpos[i]:+.2f}rad | vel {qvel[i]:+.2f} | tau {ctrl[i]:+.1f}"
            )
        return lines


def run_headless_test(model_path: Path, model_config: dict = None) -> None:
    """无界面快速自检，便于 CI 或首次运行验证。"""

    core = ArmSimulationCore(model_path, model_config)
    core.set_scenario("trajectory")
    steps = int(2.0 / core.model.opt.timestep)
    for _ in range(steps):
        core.step()
    print("Self-test completed: Simulation running normally")


def ensure_ur5e_assets(asset_root: Path) -> Path:
    """下载并缓存原厂 UR5e 模型（来自 MuJoCo Menagerie）。"""

    target_dir = asset_root / "universal_robots_ur5e"
    xml_file = target_dir / "ur5e.xml"
    if xml_file.exists():
        print(f"[AssetFetcher] UR5e 模型已存在: {xml_file}")
        return xml_file

    # 清理旧内容（若存在）
    import time
    if target_dir.exists():
        print(f"[AssetFetcher] 清理旧目录: {target_dir}")
        for attempt in range(3):
            try:
                shutil.rmtree(target_dir)
                print(f"[AssetFetcher] 清理目录成功")
                break
            except Exception as e:
                print(f"[AssetFetcher] 清理目录失败，尝试 {attempt+1}/3: {e}")
                time.sleep(1)
        else:
            raise RuntimeError("无法清理旧目录")
    
    # 重新创建目录
    target_dir.mkdir(parents=True, exist_ok=True)
    print(f"[AssetFetcher] 创建新目录: {target_dir}")
    
    # 多个下载源，优先使用国内镜像
    github_url = "https://github.com/google-deepmind/mujoco_menagerie/archive/refs/heads/main.zip"
    zip_urls = [
        "https://ghproxy.com/" + github_url,  # GitHub 加速镜像
        "https://mirror.ghproxy.com/" + github_url,  # 另一个 GitHub 加速镜像
        "https://gh-proxy.com/" + github_url,  # GitHub 代理
        github_url,  # GitHub 原始地址
    ]
    
    data = None
    for url in zip_urls:
        for attempt in range(3):  # 每个源最多重试3次
            try:
                print(f"[AssetFetcher] 尝试从 {url} 下载 (尝试 {attempt+1}/3)...")
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = resp.read()
                print(f"[AssetFetcher] 下载成功! 大小: {len(data)/1024/1024:.2f} MB")
                break
            except Exception as e:
                print(f"[AssetFetcher] 下载失败: {e}")
                if attempt < 2:
                    print(f"[AssetFetcher] 等待 3 秒后重试...")
                    import time
                    time.sleep(3)
                continue
        if data is not None:
            break
    
    if data is None:
        raise RuntimeError("无法从所有源下载 MuJoCo Menagerie，请检查网络连接或手动下载")

    # 处理不同镜像的路径前缀
    prefixes = [
        "mujoco_menagerie-main/universal_robots_ur5e/",
        "mujoco-menagerie-main/universal_robots_ur5e/"
    ]
    
    members = []
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        # 打印压缩包中的所有文件
        all_files = zf.namelist()
        print(f"[AssetFetcher] 压缩包包含 {len(all_files)} 个文件")
        
        for prefix in prefixes:
            members = [name for name in all_files if name.startswith(prefix)]
            if members:
                print(f"[AssetFetcher] 找到 {len(members)} 个 UR5e 相关文件")
                break
        
        if not members:
            raise RuntimeError("未在压缩包中找到 UR5e 资源")
        
        # 确定正确的前缀
        prefix = next(p for p in prefixes if any(m.startswith(p) for m in members))
        print(f"[AssetFetcher] 使用前缀: {prefix}")
        
        # 解压文件
        success_count = 0
        fail_count = 0
        
        for member in members:
            rel_path = Path(member[len(prefix) :])
            if not rel_path.name:
                continue
            
            dest = target_dir / rel_path
            
            # 检查是否是目录（以/结尾的路径）
            if member.endswith('/'):
                try:
                    dest.mkdir(parents=True, exist_ok=True)
                    print(f"[AssetFetcher] 创建目录: {dest}")
                    success_count += 1
                except Exception as e:
                    print(f"[AssetFetcher] 创建目录失败: {e}")
                    fail_count += 1
                continue
            
            # 确保目标目录存在
            dest_parent = dest.parent
            if not dest_parent.exists():
                try:
                    dest_parent.mkdir(parents=True, exist_ok=True)
                    print(f"[AssetFetcher] 创建目录: {dest_parent}")
                except Exception as e:
                    print(f"[AssetFetcher] 创建目录失败: {e}")
                    fail_count += 1
                    continue
            
            # 写入文件
            try:
                with zf.open(member) as src, open(dest, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                success_count += 1
                print(f"[AssetFetcher] 写入文件: {dest}")
            except Exception as e:
                print(f"[AssetFetcher] 写入文件失败: {e}")
                fail_count += 1
                continue
        
        print(f"[AssetFetcher] 解压完成: 成功 {success_count}, 失败 {fail_count}")
    
    # 验证 XML 文件是否存在
    if not xml_file.exists():
        raise RuntimeError(f"解压失败，未找到 UR5e XML 文件: {xml_file}")
    
    print(f"[AssetFetcher] UR5e 模型已准备就绪: {xml_file}")
    return xml_file


# 模型配置: 定义每个模型的名称、XML文件、关节数和描述
AVAILABLE_MODELS = {
    "ur5e": {
        "name": "UR5e",
        "xml_file": "universal_robots_ur5e/ur5e.xml",
        "joints": 6,
        "description": "Universal Robots UR5e",
        # XML actuator 是内置位置伺服 (gaintype=fixed, biastype=affine)
        # ctrl 应填目标关节角(rad)，由伺服自动计算 force = kp*(ctrl-pos) + kd*vel
        "position_actuators": True,
    },
    "panda": {
        "name": "Panda",
        "xml_file": "franka_emika_panda/panda.xml",
        "joints": 7,
        "description": "Franka Emika Panda",
        "position_actuators": True,
    },
    "kuka": {
        "name": "KUKA IIWA",
        "xml_file": "kuka_iiwa_14/iiwa14.xml",
        "joints": 7,
        "description": "KUKA LBR IIWA 14",
        "position_actuators": True,
    },
    "go2": {
        "name": "Go2",
        "xml_file": "unitree_go2/scene.xml",
        "joints": 12,
        "description": "Unitree Go2 Quadruped",
        "qpos_offset": 7,
        "qvel_offset": 6,
        "position_actuators": False,
        "gait_scale": 1.3,
        "gait_max_scale": 2.0,
    },
    "spot": {
        "name": "Spot",
        "xml_file": "boston_dynamics_spot/scene.xml",
        "joints": 12,
        "description": "Boston Dynamics Spot",
        "qpos_offset": 7,
        "qvel_offset": 6,
        "position_actuators": True,
        # Spot 对步态扰动更敏感，但允许适度增大（上限保护避免摔倒）
        "gait_scale": 0.35,
        "gait_max_scale": 0.8,
    },
    "jaka_A5": {
        "name": "JAKA A5",
        "xml_file": "jaka_A5/scene.xml",
        "joints": 6,
        "description": "JAKA A5 6-axis robot from URDF/STL assets",
        "position_actuators": True,
    },
    "jaka_A5_rvbust": {
        "name": "JAKA A5 (Rvbust Link_6)",
        "xml_file": "jaka_A5_rvbust/scene.xml",
        "joints": 6,
        "description": "Same as jaka_A5; only assets/Link_6.stl from Rvbust",
        "position_actuators": True,
    },
    "jaka_ros": {
        "name": "JAKA A5 (Official ROS)",
        "xml_file": "jaka_ros/scene.xml",
        "joints": 6,
        "description": "Official JAKA ROS URDF and meshes converted directly to MuJoCo",
        "position_actuators": True,
    },
}


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MuJoCo Robot Interactive Demo")
    parser.add_argument(
        "--headless-test",
        action="store_true",
        help="Run 2s self-test in headless mode and exit",
    )
    parser.add_argument(
        "--model",
        choices=list(AVAILABLE_MODELS.keys()),
        default="jaka_A5_rvbust",
        help=f"Select model to load (default jaka_A5_rvbust): {', '.join(AVAILABLE_MODELS.keys())}",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> None:
    ensure_dependencies()
    args = parse_args(argv or sys.argv[1:])
    asset_root = Path(__file__).parent / "assets"
    
    # 获取模型配置
    model_config = AVAILABLE_MODELS[args.model]
    asset_path = asset_root / model_config["xml_file"]
    
    # 检查模型文件是否存在
    if not asset_path.exists():
        print(f"[AssetFetcher] Model file not found: {asset_path}")
        print(f"[AssetFetcher] Please extract model files to assets directory")
        return
    
    if args.headless_test:
        run_headless_test(asset_path, model_config)
        return
    
    app = ArmSimApp(asset_path, model_config, args.model)
    app.run()


if __name__ == "__main__":
    main()
