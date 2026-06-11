#!/usr/bin/env python3
"""
MuJoCo Robot Simulation with PySide6 GUI
将 MuJoCo 仿真嵌入 PySide6 界面的实现
"""

import os
import sys
import time
import math
from functools import partial
from pathlib import Path
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple
from enum import Enum
import numpy as np

# PySide6 imports
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QSlider, QLabel, QGroupBox, QComboBox, QFrame,
    QSizePolicy, QGridLayout, QMessageBox,
    QScrollArea, QDoubleSpinBox, QListWidget, QListWidgetItem,
    QDialog,
)
from PySide6.QtCore import Qt, QTimer, Signal, QSize, QThread
from PySide6.QtGui import (
    QAction, QActionGroup, QKeySequence,
    QFont, QPalette, QColor, QSurfaceFormat, QGuiApplication,
)
from PySide6.QtOpenGLWidgets import QOpenGLWidget

# MuJoCo imports
import mujoco

# Import simulation core from the local simulation backend package.
from .interactive_arm_demo import (
    ArmSimulationCore, ControlState, ScenarioBase,
    ManualScenario, TrajectoryScenario, PickAndPlaceScenario,
    PathExecutionScenario,
    AVAILABLE_MODELS, PANEL_WIDTH
)
from .collision_manager import CollisionManager
from .path_planner import RRTConnect, PlanningResult
from .real_robot_joint_limits import merge_sim_and_real_joint_limits
from .scene_floor_runtime import resolve_model_xml_with_scene_floor
from .tool_tcp_xml import resolve_model_xml_with_tool_tcp
from .demo_controller import DemoController
from .tcp_sync.calibration import apply_tcp_calib_left, load_tcp_calib_T_left
from .tcp_sync.site_ik import (
    has_pose_ik_support,
    solve_site_pose_ik,
    solve_site_position_ik,
)
from .weld_collision_filter import (
    contact_involves_moving_body,
    format_contact_pair,
    is_robot_fixture_contact,
    is_scene_floor_contact,
    normalize_contact_pair,
)
from .weld_collision_policy import WeldContactInfo, classify_weld_contact
from .weld_joint_planner import (
    choose_joint_solution_by_continuity,
    connect_joint_waypoints,
    plan_joint_connection,
    unwrap_joint_solution_near_reference,
)
from .weld_motion_plan import (
    WeldMotionSegment,
    apply_weld_endpoint_poses_to_plan,
    build_weld_motion_waypoints,
    segment_allows_position_fallback,
    segment_tangent_at,
    segment_verification_index,
)
from .weld_path_runtime import WeldPathRuntimeConfig
from .weld_pose import (
    WeldPoseGuide,
    iter_adaptive_weld_rotmat_candidates,
    iter_standoff_target_positions,
    nominal_fillet_weld_rotmat,
    rotmat_signature,
    weld_standoff_direction,
    weld_pose_guide_is_usable,
    weld_pose_guide_unusable_reason,
    weld_tcp_target_position_m,
)
from welding_app.backend.simulation.point_cloud_gl import SimulationPointCloudGL
from welding_app.backend.simulation.line_overlay_gl import SimulationLineOverlayGL
from welding_app.config import (
    DEFAULT_SIM_MODEL_KEY,
    SIMULATION_GL_WIDGET_INTERVAL_MS,
    SIMULATION_POINT_CLOUD_DEFAULT_RGB_01,
    SIMULATION_POINT_CLOUD_GL_POINT_SIZE,
    SIMULATION_POINT_CLOUD_MAX_POINTS,
    SIMULATION_POINT_CLOUD_MUJOCO_FALLBACK_MAX,
    SIMULATION_POINT_CLOUD_RADIUS_M,
    SIMULATION_POINT_CLOUD_USE_GL,
)

# 「帮助 → 操作说明」对话框正文（与侧栏原说明一致并略作补充）
_OPERATION_HELP_TEXT = (
    "<p style='margin-top:0'><b>菜单与模型</b><br>"
    "· 顶部「机械臂 / 模型」切换机器人；「演示」切换场景（手动控制 / 轨迹演示 / 抓取放置）。</p>"
    "<p><b>视图</b><br>"
    "· 鼠标：左键旋转视角，右键缩放，中键平移。<br>"
    "· 左下角可显示鼠标在场景中的近似三维坐标；机械臂场景含棋盘格地面与参考网格线。</p>"
    "<p><b>关节与快捷键</b><br>"
    "· 右侧「各轴控制」滑块调节各关节；键盘 1–6 微调关节。<br>"
    "· <b>Space</b>：暂停 / 继续；<b>R</b>：重置仿真。<br>"
    "· <b>F1–F3</b>：切换场景（与「演示」菜单一致）。点击左侧仿真区后快捷键优先作用于仿真。</p>"
    "<p><b>路径规划与拖拽（机械臂）</b><br>"
    "· 右侧「路径规划」面板设定起点/终点、拖拽 TCP、开始规划与执行路径（在左侧仿真视图中操作）。<br>"
    "· 「拖拽设起点」：拖拽<b>真实机器人</b>到起始位姿，确认后写入。<br>"
    "· 「拖拽设终点」：拖拽<b>橙色虚拟机器人</b>到目标位姿（真实机器人不动），"
    "类似 ROS2 MoveIt 交互方式。</p>"
    "<p><b>障碍物</b><br>"
    "· 菜单「工具」→「障碍物管理…」打开弹窗，添加/删除障碍物（仅机械臂模型）。</p>"
)


class ObstacleManagerDialog(QDialog):
    """机械臂障碍物管理（独立弹窗）。"""

    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main)
        self._main = main
        self.setWindowTitle("障碍物管理")
        self.setMinimumWidth(380)
        self.setModal(False)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        shape_row = QHBoxLayout()
        shape_row.addWidget(QLabel("形状:"))
        self.obs_shape_combo = QComboBox()
        self.obs_shape_combo.addItems(["box", "sphere", "cylinder"])
        self.obs_shape_combo.setFocusPolicy(Qt.NoFocus)
        shape_row.addWidget(self.obs_shape_combo)
        layout.addLayout(shape_row)

        layout.addWidget(QLabel("位置 (x, y, z):"))
        pos_row = QHBoxLayout()
        self.obs_px = main._make_spinbox(-2.0, 2.0, 0.4)
        self.obs_py = main._make_spinbox(-2.0, 2.0, 0.0)
        self.obs_pz = main._make_spinbox(-1.0, 2.0, 0.4)
        pos_row.addWidget(self.obs_px)
        pos_row.addWidget(self.obs_py)
        pos_row.addWidget(self.obs_pz)
        layout.addLayout(pos_row)

        layout.addWidget(QLabel("尺寸 (半径/半长):"))
        size_row = QHBoxLayout()
        self.obs_sx = main._make_spinbox(0.01, 1.0, 0.05)
        self.obs_sy = main._make_spinbox(0.01, 1.0, 0.05)
        self.obs_sz = main._make_spinbox(0.01, 1.0, 0.15)
        size_row.addWidget(self.obs_sx)
        size_row.addWidget(self.obs_sy)
        size_row.addWidget(self.obs_sz)
        layout.addLayout(size_row)

        btn_row = QHBoxLayout()
        add_btn = QPushButton("添加障碍物")
        add_btn.setFocusPolicy(Qt.NoFocus)
        add_btn.clicked.connect(main._on_add_obstacle)
        btn_row.addWidget(add_btn)
        preset_btn = QPushButton("添加预设")
        preset_btn.setFocusPolicy(Qt.NoFocus)
        preset_btn.clicked.connect(main._on_add_preset_obstacle)
        btn_row.addWidget(preset_btn)
        layout.addLayout(btn_row)

        self.obstacle_list = QListWidget()
        self.obstacle_list.setMinimumHeight(120)
        self.obstacle_list.setFocusPolicy(Qt.NoFocus)
        layout.addWidget(self.obstacle_list)

        btn_row2 = QHBoxLayout()
        del_btn = QPushButton("删除选中")
        del_btn.setFocusPolicy(Qt.NoFocus)
        del_btn.clicked.connect(main._on_remove_obstacle)
        btn_row2.addWidget(del_btn)
        clear_btn = QPushButton("清除全部")
        clear_btn.setFocusPolicy(Qt.NoFocus)
        clear_btn.clicked.connect(main._on_clear_obstacles)
        btn_row2.addWidget(clear_btn)
        layout.addLayout(btn_row2)

        close_btn = QPushButton("关闭")
        close_btn.setFocusPolicy(Qt.NoFocus)
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.setStyleSheet("""
            QDialog { background-color: #1e1e24; }
            QLabel { color: #e0e0e0; font-size: 12px; }
            QPushButton {
                background-color: #3a3a45; color: #ffffff; border: none;
                border-radius: 6px; padding: 8px 14px; font-size: 13px;
            }
            QPushButton:hover { background-color: #4a4a55; }
            QComboBox {
                background-color: #2a2a32; color: #ddd; border: 1px solid #3a3a45;
                border-radius: 4px; padding: 4px 8px; font-size: 12px;
            }
            QListWidget {
                background-color: #2a2a32; color: #ccc; border: 1px solid #3a3a45;
                border-radius: 4px; font-size: 11px;
            }
            QListWidget::item:selected { background-color: #4a9eff; }
            QDoubleSpinBox {
                background-color: #2a2a32; color: #ddd; border: 1px solid #3a3a45;
                border-radius: 4px; padding: 2px 6px; font-size: 12px;
            }
        """)


class PlanningWorker(QThread):
    """在后台线程中执行路径规划，避免阻塞 GUI。"""

    finished = Signal(object)

    def __init__(self, planner: RRTConnect, start: np.ndarray, goal: np.ndarray):
        super().__init__()
        self.planner = planner
        self.start_cfg = start
        self.goal_cfg = goal

    def run(self):
        result = self.planner.plan(self.start_cfg, self.goal_cfg)
        self.finished.emit(result)


class MuJoCoGLWidget(QOpenGLWidget):
    """
    MuJoCo OpenGL 渲染窗口
    使用 Qt 的 OpenGL 支持进行渲染
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(800, 600)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        # 仿真核心
        self.core = None
        self.model_key = DEFAULT_SIM_MODEL_KEY
        self._mirror_real_robot_enabled = False
        
        # 延迟初始化标志
        self._pending_context = False
        
        # 渲染相关
        self.scene = None
        self.context = None
        self.camera = None
        self.opt = None
        self._last_viewport_size = (0, 0)  # 用于 resize 时更新 offscreen
        
        # 相机控制
        self.left_pressed = False
        self.right_pressed = False
        self.middle_pressed = False
        self.last_pos = None
        
        # 渲染 / 仿真定时器：模型加载且视口可见时再启动（见 set_viewport_rendering_enabled）
        self.render_timer = QTimer(self)
        self.render_timer.timeout.connect(self.update)
        self._render_interval_ms = int(SIMULATION_GL_WIDGET_INTERVAL_MS)

        self.sim_timer = QTimer(self)
        self.sim_timer.timeout.connect(self.step_simulation)
        self._viewport_rendering_enabled = True
        
        self.accumulator = 0.0
        self.fps = 60.0
        self.last_time = time.perf_counter()
        
        # 路径可视化标记 (末端执行器 3D 位置列表)
        self.path_markers: list = []
        self.camera_point_cloud_points: np.ndarray | None = None
        self.camera_point_cloud_colors: np.ndarray | None = None
        self.weld_line_overlay: list[np.ndarray] = []
        self._weld_line_gl = SimulationLineOverlayGL()
        self._pc_gl = SimulationPointCloudGL()
        self._use_gl_point_cloud = bool(SIMULATION_POINT_CLOUD_USE_GL)
        self._gl_point_cloud_disabled = False
        self._gl_point_size_px = float(SIMULATION_POINT_CLOUD_GL_POINT_SIZE)
        self._last_point_cloud_drawn = 0
        self._last_point_cloud_total = 0
        self._floor_reflection_enabled = False

        # 幽灵机器人 (Ghost) — 起点/终点半透明显示
        self.start_ghost_config: np.ndarray | None = None
        self.goal_ghost_config: np.ndarray | None = None
        self._ghost_data: mujoco.MjData | None = None

        # 鼠标 3D 位置显示
        self.mouse_3d_pos: np.ndarray | None = None

        # IK 拖拽模式 (MoveIt-style Interactive Marker)
        self.drag_mode: str | None = None
        self.selected_joint_idx: int = -1
        self._was_paused_before_drag: bool = False
        self._drag_axis: int = -1           # -1=free, 0=X, 1=Y, 2=Z
        self._gizmo_hover_axis: int = -1    # 鼠标悬停在哪个轴
        self._ik_target: np.ndarray | None = None
        self._last_mouse_pos = None         # 增量拖拽用
        self._goal_drag_data: mujoco.MjData | None = None

        # 启用鼠标追踪
        self.setMouseTracking(True)
        # 使仿真区可接收键盘焦点，便于按键控制
        self.setFocusPolicy(Qt.StrongFocus)
        
    def initializeGL(self):
        """OpenGL 初始化（Qt 在首次显示时调用）"""
        if self._pending_context and self.core is not None:
            self._ensure_context()
        
    def _ensure_context(self):
        """在 OpenGL 上下文可用时创建 MuJoCo 渲染上下文，若尺寸变化则 resize。"""
        if self.core is None:
            return
        if self.context is None:
            self.context = mujoco.MjrContext(self.core.model, mujoco.mjtFontScale.mjFONTSCALE_150)
            self._pending_context = False
        w, h = self.width(), self.height()
        if w > 0 and h > 0 and (w, h) != self._last_viewport_size:
            mujoco.mjr_resizeOffscreen(w, h, self.context)
            self._last_viewport_size = (w, h)
        
    def initialize_simulation(self, model_path, model_config, model_key):
        """初始化仿真"""
        self.model_key = model_key
        self.core = ArmSimulationCore(model_path, model_config)
        
        # maxgeom 需足够大：updateScene 填满后若超限会丢弃末尾几何体（障碍物常在 XML 末尾）
        self.scene = mujoco.MjvScene(self.core.model, maxgeom=self._scene_maxgeom())
        
        # 延迟创建渲染上下文直到第一次 paintGL
        self.context = None
        self._pending_context = True
        
        # 设置相机
        self.camera = mujoco.MjvCamera()
        mujoco.mjv_defaultFreeCamera(self.core.model, self.camera)
        
        # 根据模型类型调整相机
        if model_key in ["go2", "spot"]:
            self.camera.distance = 3.5
            self.camera.azimuth = 90
            self.camera.elevation = -15
            self.camera.lookat[2] = 0.5
        else:
            self.camera.distance = 2.2
            self.camera.azimuth = 145
            self.camera.elevation = -20
        
        self.opt = mujoco.MjvOption()
        mujoco.mjv_defaultOption(self.opt)
        self._enable_ground_reflection()
        self.core.mirror_real_robot = self._mirror_real_robot_enabled
        # 勿将 geomgroup 全开：group 3 为碰撞近似（胶囊等），与 group 2 网格同时显示会
        # 叠在一起，KUKA/UR 等 Menagerie 模型会变色、变形。默认 [1,1,1,0,0,0] 即可；
        # 障碍物已放在 group 2，仍可正常显示。
        self._sync_viewport_timers()

    def set_viewport_rendering_enabled(self, enabled: bool) -> None:
        """切到点云页、离开任务执行页或窗口最小化时暂停定时器，降低空闲占用。"""
        enabled = bool(enabled)
        if self._viewport_rendering_enabled == enabled:
            return
        self._viewport_rendering_enabled = enabled
        self._sync_viewport_timers()

    def _sync_viewport_timers(self) -> None:
        should_run = bool(self._viewport_rendering_enabled and self.core is not None)
        if should_run:
            if not self.render_timer.isActive():
                self.render_timer.start(self._render_interval_ms)
            if not self.sim_timer.isActive():
                self.sim_timer.start(16)
                self.last_time = time.perf_counter()
            self.update()
            return
        if self.render_timer.isActive():
            self.render_timer.stop()
        if self.sim_timer.isActive():
            self.sim_timer.stop()

    def switch_model(self, model_path, model_config, model_key):
        """切换模型"""
        self.model_key = model_key
        self.core = ArmSimulationCore(model_path, model_config)
        self.core.mirror_real_robot = self._mirror_real_robot_enabled
        self.scene = mujoco.MjvScene(self.core.model, maxgeom=self._scene_maxgeom())
        self._enable_ground_reflection()
        # 重新创建渲染上下文（model 变更后必须新建）
        self.context = mujoco.MjrContext(self.core.model, mujoco.mjtFontScale.mjFONTSCALE_150)
        self._last_viewport_size = (0, 0)
        # 重置相机
        mujoco.mjv_defaultFreeCamera(self.core.model, self.camera)
        if model_key in ["go2", "spot"]:
            self.camera.distance = 3.5
            self.camera.azimuth = 90
            self.camera.elevation = -15
            self.camera.lookat[2] = 0.5
        else:
            self.camera.distance = 2.2
            self.camera.azimuth = 145
            self.camera.elevation = -20
        self._enable_ground_reflection()
        self._ghost_data = None
        self._goal_drag_data = None
        self._sync_viewport_timers()

    def reload_model_preserve_pose(self, model_path, model_config, model_key) -> None:
        """重载 MJCF（如注入配准工件）时保留当前关节位姿与相机视角。"""
        if self.core is None:
            self.initialize_simulation(model_path, model_config, model_key)
            return

        core = self.core
        saved_qpos = core.data.qpos.copy()
        saved_qvel = core.data.qvel.copy()
        saved_scenario = core.active_name
        saved_paused = core.control_state.paused
        saved_mirror_targets = (
            core._mirror_joint_targets.copy()
            if core._mirror_joint_targets is not None
            else None
        )
        saved_camera = (
            float(self.camera.distance),
            float(self.camera.azimuth),
            float(self.camera.elevation),
            np.asarray(self.camera.lookat, dtype=np.float64).copy(),
        )

        self.model_key = model_key
        self.core = ArmSimulationCore(model_path, model_config)
        self.core.mirror_real_robot = self._mirror_real_robot_enabled
        self.scene = mujoco.MjvScene(self.core.model, maxgeom=self._scene_maxgeom())
        self._enable_ground_reflection()
        if self.context is not None:
            self.context = mujoco.MjrContext(self.core.model, mujoco.mjtFontScale.mjFONTSCALE_150)
            self._last_viewport_size = (0, 0)

        core = self.core
        nq = min(len(saved_qpos), len(core.data.qpos))
        nv = min(len(saved_qvel), len(core.data.qvel))
        core.data.qpos[:nq] = saved_qpos[:nq]
        core.data.qvel[:nv] = saved_qvel[:nv]
        mujoco.mj_forward(core.model, core.data)

        off = core.qpos_offset
        nj = core.num_joints
        joint_targets = core.data.qpos[off : off + nj].copy()
        core.control_state.manual_targets = joint_targets
        core.control_state.paused = saved_paused
        if saved_mirror_targets is not None and len(saved_mirror_targets) == nj:
            core._mirror_joint_targets = saved_mirror_targets.copy()
        if core.position_actuators:
            core.data.ctrl[:nj] = joint_targets

        if saved_scenario in core.scenarios:
            core.set_scenario(saved_scenario)
            core.data.qpos[:nq] = saved_qpos[:nq]
            core.data.qvel[:nv] = saved_qvel[:nv]
            core.control_state.manual_targets = joint_targets
            mujoco.mj_forward(core.model, core.data)

        dist, azimuth, elevation, lookat = saved_camera
        self.camera.distance = dist
        self.camera.azimuth = azimuth
        self.camera.elevation = elevation
        self.camera.lookat[:] = lookat
        self._ghost_data = None
        self._goal_drag_data = None
        self._sync_viewport_timers()
        self.update()

    def _scene_maxgeom(self) -> int:
        return max(10000, int(SIMULATION_POINT_CLOUD_MUJOCO_FALLBACK_MAX) + 10000)

    def _reflection_flag_index(self) -> int:
        try:
            return int(mujoco.mjtRndFlag.mjRND_REFLECTION)
        except AttributeError:
            return 2

    def _enable_ground_reflection(self) -> None:
        """Disable MuJoCo floor reflection to avoid mirrored weld/path overlays."""
        self._floor_reflection_enabled = False
        self._apply_floor_reflection_policy()

    def _apply_floor_reflection_policy(self) -> None:
        """有相机点云叠加时关闭地面反射，避免 Z>0 的点云在地面下出现镜像副本。"""
        if self.scene is None:
            return
        self.scene.flags[self._reflection_flag_index()] = 0

    def _fit_camera_to_points(self, points_m: np.ndarray) -> None:
        """点云叠加后把自由相机对准点云与机器人基座，并保持足够视距避免穿入点云。"""
        if self.camera is None:
            return
        pts = np.asarray(points_m, dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] != 3 or len(pts) == 0:
            return
        finite = np.isfinite(pts).all(axis=1)
        pts = pts[finite]
        if len(pts) == 0:
            return
        anchors = np.vstack([pts, np.zeros((1, 3), dtype=np.float64)])
        lo = anchors.min(axis=0)
        hi = anchors.max(axis=0)
        center = 0.5 * (lo + hi)
        radius = 0.5 * float(np.linalg.norm(hi - lo))
        if not np.isfinite(radius) or radius < 1e-4:
            radius = 0.35
        self.camera.lookat[:] = center
        # 视距过小会把相机放进点云内部，导致整团点被近裁剪面裁掉。
        self.camera.distance = float(np.clip(max(radius * 4.5, 1.8), 1.8, 8.0))
        self.camera.elevation = -22.0

    def step_simulation(self):
        """步进仿真"""
        if self.core is None:
            return
            
        now = time.perf_counter()
        dt = now - self.last_time
        self.last_time = now
        self.accumulator += dt

        timestep = self.core.model.opt.timestep
        # 限制最多补跑 4 步，防止帧延迟后爆发补偿造成跳变抖动
        self.accumulator = min(self.accumulator, timestep * 4)
        while self.accumulator >= timestep:
            self.core.step()
            self.accumulator -= timestep
            
        # 更新 FPS
        if dt > 0:
            self.fps = 0.9 * self.fps + 0.1 * (1.0 / dt)

    def set_mirror_real_robot(self, enabled: bool) -> None:
        """将实机关节角同步为仿真期望位形（需在 ``manual`` 等关节空间场景下使用）。"""
        self._mirror_real_robot_enabled = bool(enabled)
        if self.core is not None:
            self.core.mirror_real_robot = self._mirror_real_robot_enabled
            if enabled:
                try:
                    self.core.set_scenario("manual")
                except ValueError:
                    pass

    def apply_mirror_joint_positions(self, radians: Sequence[float]) -> None:
        if self.core is None or not self.core.mirror_real_robot:
            return
        self.core.apply_mirror_joint_pose_direct(radians)

    def set_camera_point_cloud_overlay(
        self,
        points_m: np.ndarray,
        colors: np.ndarray | None = None,
        *,
        max_points: int = SIMULATION_POINT_CLOUD_MAX_POINTS,
    ) -> None:
        points = np.asarray(points_m, dtype=np.float64)
        if points.ndim != 2 or points.shape[1] != 3:
            raise ValueError("Simulation point cloud overlay expects Nx3 points in meters.")

        finite = np.isfinite(points).all(axis=1)
        n_before = int(len(points))
        points = points[finite]
        color_values = None
        if colors is not None:
            color_arr = np.asarray(colors)
            if len(color_arr) == n_before:
                color_arr = color_arr[finite]
            if len(color_arr) == len(points):
                if color_arr.dtype.kind in {"u", "i"}:
                    color_arr = color_arr.astype(np.float32) / 255.0
                color_values = np.clip(color_arr.astype(np.float32), 0.0, 1.0)

        max_points = int(max_points)
        if max_points > 0 and len(points) > max_points:
            step = int(np.ceil(len(points) / max_points))
            points = points[::step]
            if color_values is not None:
                color_values = color_values[::step]

        self.camera_point_cloud_points = points
        self.camera_point_cloud_colors = color_values
        self._last_point_cloud_total = int(len(points))
        self._last_point_cloud_drawn = 0

        use_gl = self._use_gl_point_cloud and not self._gl_point_cloud_disabled
        if use_gl:
            uploaded = self._pc_gl.upload(
                points.astype(np.float32, copy=False),
                color_values,
                point_size_px=self._gl_point_size_px,
            )
            self._last_point_cloud_drawn = int(uploaded)
            if uploaded == 0 and len(points) > 0:
                use_gl = False
                self._gl_point_cloud_disabled = True
        if not use_gl:
            self._pc_gl.clear()
            self._cap_points_for_mujoco_sphere_fallback()
            if self.render_timer.isActive():
                self.render_timer.setInterval(max(self._render_interval_ms, 33))

        self._fit_camera_to_points(points)
        self._apply_floor_reflection_policy()
        self.update()

    def clear_camera_point_cloud_overlay(self) -> None:
        self.camera_point_cloud_points = None
        self.camera_point_cloud_colors = None
        self._last_point_cloud_drawn = 0
        self._last_point_cloud_total = 0
        self._gl_point_cloud_disabled = False
        self._pc_gl.clear()
        if self.render_timer.isActive():
            self.render_timer.setInterval(self._render_interval_ms)
        self._apply_floor_reflection_policy()
        self.update()

    def set_weld_line_overlay(self, lines_m: list[np.ndarray]) -> None:
        clean: list[np.ndarray] = []
        for line in lines_m:
            points = np.asarray(line, dtype=np.float64)
            if points.ndim != 2 or points.shape[1] != 3:
                continue
            points = points[np.isfinite(points).all(axis=1)]
            if len(points) >= 2:
                clean.append(points.copy())
        self.weld_line_overlay = clean
        self._weld_line_gl.upload(clean, line_width_px=5.0)
        self._apply_floor_reflection_policy()
        self.update()

    def clear_weld_line_overlay(self) -> None:
        self.weld_line_overlay = []
        self._weld_line_gl.clear()
        self._apply_floor_reflection_policy()
        self.update()

    def _cap_points_for_mujoco_sphere_fallback(self) -> None:
        """MuJoCo decor spheres are CPU-heavy; keep a low cap when GL is off."""
        points = self.camera_point_cloud_points
        if points is None:
            return
        cap = int(SIMULATION_POINT_CLOUD_MUJOCO_FALLBACK_MAX)
        if len(points) <= cap:
            return
        step = int(np.ceil(len(points) / cap))
        points = points[::step]
        colors = self.camera_point_cloud_colors
        if colors is not None:
            colors = colors[::step]
        self.camera_point_cloud_points = points
        self.camera_point_cloud_colors = colors
        self._last_point_cloud_total = int(len(points))

    def apply_real_tcp_pose_mm_rad(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_rad: float,
        ry_rad: float,
        rz_rad: float,
    ) -> tuple[bool, str]:
        """实机 TCP（mm + 弧度）→ IK → 写入当前仿真。需模型含 ``attachment_site``。"""
        if self.core is None:
            return False, "仿真未初始化"
        site_id = self._get_ee_site_id()
        if site_id < 0:
            return False, "当前模型无 attachment_site，无法做 TCP IK"

        T_left = load_tcp_calib_T_left()
        tgt_m, R_pose = apply_tcp_calib_left(T_left, x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad)
        model = self.core.model
        data = self.core.data
        off = self.core.qpos_offset
        v0 = self.core.qvel_offset
        n = self.core.num_joints
        limits = self.core.joint_limits

        self.core.mirror_real_robot = False
        try:
            if has_pose_ik_support() and n >= 6:
                ok = solve_site_pose_ik(
                    model,
                    data,
                    site_id=site_id,
                    target_pos_m=tgt_m,
                    target_rotmat=R_pose,
                    qpos_offset=off,
                    qvel_offset=v0,
                    num_joints=n,
                    joint_limits=limits,
                )
            else:
                ok = solve_site_position_ik(
                    model,
                    data,
                    site_id=site_id,
                    target_pos_m=tgt_m,
                    qpos_offset=off,
                    qvel_offset=v0,
                    num_joints=n,
                    joint_limits=limits,
                )
        except Exception as exc:  # noqa: BLE001
            return False, str(exc)

        joints = np.asarray(data.qpos[off : off + n], dtype=np.float64).copy()
        self.core.control_state.manual_targets[:] = joints
        if self.core.position_actuators:
            self.core.data.ctrl[:n] = joints
        data.qvel[v0 : v0 + n] = 0.0
        try:
            self.core.set_scenario("manual")
        except ValueError:
            pass
        mujoco.mj_forward(model, data)
        return ok, ""

    def paintGL(self):
        """OpenGL 绘制：在 Qt 已把当前上下文设为 current 时调用，确保 MuJoCo 正确渲染。"""
        if self.core is None or self.scene is None:
            return
        self._ensure_context()
        if self.context is None:
            return
        width = self.width()
        height = self.height()
        if width <= 0 or height <= 0:
            return

        mujoco.mjv_updateScene(
            self.core.model, self.core.data, self.opt, None,
            self.camera, mujoco.mjtCatBit.mjCAT_ALL, self.scene,
        )
        self._scene_ngeom_real = self.scene.ngeom
        self._draw_floor_grid()
        goal_alpha = 0.80 if self.drag_mode == "goal" else 0.50
        self._draw_goal_ghost_robot(
            self.goal_ghost_config, [1.0, 0.85, 0.1, goal_alpha])
        self._draw_path_markers()
        self._draw_gizmo()
        self._draw_drag_highlight()
        if not self._use_gl_point_cloud or self._gl_point_cloud_disabled:
            self._draw_camera_point_cloud()
        self._draw_weld_line_overlay()
        self._apply_floor_reflection_policy()
        viewport = mujoco.MjrRect(0, 0, width, height)
        mujoco.mjr_render(viewport, self.scene, self.context)
        if (
            self._use_gl_point_cloud
            and not self._gl_point_cloud_disabled
            and self._pc_gl.count > 0
        ):
            drawn = self._pc_gl.draw(
                scene_camera=self.scene.camera[0],
                viewport_width=width,
                viewport_height=height,
            )
            if drawn == 0:
                self._gl_point_cloud_disabled = True
                self._cap_points_for_mujoco_sphere_fallback()
                self.update()
            else:
                self._last_point_cloud_drawn = drawn
        if self._weld_line_gl.count > 0:
            self._weld_line_gl.draw()
        self._draw_overlays(width, height)
        
    def resizeGL(self, w: int, h: int):
        """视口尺寸变化时更新 MuJoCo 离屏缓冲。"""
        super().resizeGL(w, h)
        if w > 0 and h > 0 and self.context is not None:
            mujoco.mjr_resizeOffscreen(w, h, self.context)
            self._last_viewport_size = (w, h)
        
    def mousePressEvent(self, event):
        self.last_pos = event.pos()
        if event.button() == Qt.LeftButton:
            self.left_pressed = True
            if self.drag_mode is not None:
                self._start_tcp_drag(event.pos())
        elif event.button() == Qt.RightButton:
            self.right_pressed = True
        elif event.button() == Qt.MiddleButton:
            self.middle_pressed = True
        self.mouse_3d_pos = self._get_mouse_3d_pos(event.pos())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.left_pressed = False
            self._last_mouse_pos = None
        elif event.button() == Qt.RightButton:
            self.right_pressed = False
        elif event.button() == Qt.MiddleButton:
            self.middle_pressed = False

    def mouseMoveEvent(self, event):
        if self.last_pos is None or self.camera is None:
            self.last_pos = event.pos()
            return
        pos = event.pos()
        dx = pos.x() - self.last_pos.x()
        dy = pos.y() - self.last_pos.y()

        if (self.drag_mode is not None
                and self.left_pressed
                and self._ik_target is not None):
            self._update_tcp_drag(pos)
            self.last_pos = pos
            return

        if self.left_pressed or self.right_pressed or self.middle_pressed:
            w, h = self.width(), self.height()
            if self.left_pressed and self.drag_mode is None:
                action = mujoco.mjtMouse.mjMOUSE_ROTATE_V
            elif self.right_pressed:
                action = mujoco.mjtMouse.mjMOUSE_ZOOM
            elif self.middle_pressed:
                action = mujoco.mjtMouse.mjMOUSE_MOVE_H
            else:
                self.last_pos = pos
                return
            mujoco.mjv_moveCamera(
                self.core.model, action, dx / w, dy / h,
                self.scene, self.camera,
            )
        else:
            self.mouse_3d_pos = self._get_mouse_3d_pos(pos)
            if self.drag_mode is not None:
                self._gizmo_hover_axis = self._hit_test_gizmo(pos)
        self.last_pos = pos
        
    def wheelEvent(self, event):
        """鼠标滚轮事件"""
        if self.camera is None:
            return
        delta = event.angleDelta().y() / 120
        self.camera.distance *= (0.9 if delta > 0 else 1.1)
        
    def handle_key(self, key: int) -> bool:
        """处理仿真相关按键，返回 True 表示已处理。供主窗口转发按键时调用。"""
        if self.core is None:
            return False
        if key == Qt.Key_1:
            self.core.nudge_joint(0, 1)
        elif key == Qt.Key_2:
            self.core.nudge_joint(0, -1)
        elif key == Qt.Key_3:
            self.core.nudge_joint(1, 1)
        elif key == Qt.Key_4:
            self.core.nudge_joint(1, -1)
        elif key == Qt.Key_5:
            self.core.nudge_joint(2, 1)
        elif key == Qt.Key_6:
            self.core.nudge_joint(2, -1)
        elif key == Qt.Key_F1:
            self.core.set_scenario("manual")
        elif key == Qt.Key_F2:
            self.core.set_scenario("trajectory")
        elif key == Qt.Key_F3:
            self.core.set_scenario("pick")
        elif key == Qt.Key_Space:
            self.core.control_state.paused = not self.core.control_state.paused
        elif key == Qt.Key_R:
            self.core.reset()
        else:
            return False
        return True

    def keyPressEvent(self, event):
        """键盘按下事件（仅当本控件有焦点时收到）。"""
        if self.handle_key(event.key()):
            event.accept()
        else:
            super().keyPressEvent(event)

    # ==================================================================
    #  地板网格
    # ==================================================================

    def _draw_floor_grid(self) -> None:
        if self.scene is None or self.core is None:
            return
        if self.camera_point_cloud_points is not None:
            return
        extent = 1.5
        step = 0.25
        z = 0.001
        gray = np.array([0.35, 0.35, 0.38, 0.25], dtype=np.float32)
        val = -extent
        while val <= extent + 1e-6:
            if self.scene.ngeom + 2 >= self.scene.maxgeom:
                break
            for is_y in (False, True):
                g = self.scene.geoms[self.scene.ngeom]
                if is_y:
                    mujoco.mjv_connector(
                        g, mujoco.mjtGeom.mjGEOM_LINE, 0.001,
                        np.array([val, -extent, z]),
                        np.array([val, extent, z]))
                else:
                    mujoco.mjv_connector(
                        g, mujoco.mjtGeom.mjGEOM_LINE, 0.001,
                        np.array([-extent, val, z]),
                        np.array([extent, val, z]))
                g.rgba[:] = gray
                self.scene.ngeom += 1
            val += step
        if self.scene.ngeom + 2 < self.scene.maxgeom:
            gx = self.scene.geoms[self.scene.ngeom]
            mujoco.mjv_connector(
                gx, mujoco.mjtGeom.mjGEOM_LINE, 0.002,
                np.array([-extent, 0.0, z]),
                np.array([extent, 0.0, z]))
            gx.rgba[:] = [0.85, 0.2, 0.2, 0.6]
            self.scene.ngeom += 1
            gy = self.scene.geoms[self.scene.ngeom]
            mujoco.mjv_connector(
                gy, mujoco.mjtGeom.mjGEOM_LINE, 0.002,
                np.array([0.0, -extent, z]),
                np.array([0.0, extent, z]))
            gy.rgba[:] = [0.2, 0.85, 0.2, 0.6]
            self.scene.ngeom += 1

    # ==================================================================
    #  幽灵机器人 (Ghost)
    # ==================================================================

    def _draw_goal_ghost_robot(self, config, rgba) -> None:
        """终点黄色虚拟臂：仅用碰撞体与简单几何体（mjv_initGeom），不画 mesh。

        避免「先 mjv_updateScene(ghost) 再 updateScene(真实) 后复制 geom」导致
        dataid/场景缓冲与 GPU 不一致而出现全屏花屏；mesh 用 initGeom 也不完整。
        Menagerie 机械臂的 group3 胶囊链可表达整臂姿态。
        """
        if config is None or self.core is None or self.scene is None:
            return
        model = self.core.model
        off = self.core.qpos_offset
        n = self.core.num_joints
        real_q = self.core.data.qpos[off:off + n]
        if np.allclose(config[:n], real_q, atol=1e-3):
            return
        if self._ghost_data is None:
            self._ghost_data = mujoco.MjData(model)
        mujoco.mj_resetData(model, self._ghost_data)
        nn = min(n, len(config))
        self._ghost_data.qpos[off:off + nn] = config[:nn]
        if model.nkey > 0:
            key_qpos = model.key_qpos[0]
            for i in range(model.nq):
                if i < off or i >= off + nn:
                    self._ghost_data.qpos[i] = key_qpos[i]
        mujoco.mj_forward(model, self._ghost_data)

        color = np.array(rgba, dtype=np.float32)
        decor_cat = int(mujoco.mjtCatBit.mjCAT_DECOR)
        mesh_t = int(mujoco.mjtGeom.mjGEOM_MESH)

        for g_id in range(model.ngeom):
            if self.scene.ngeom >= self.scene.maxgeom:
                break
            if model.geom_bodyid[g_id] == 0:
                continue
            grp = int(model.geom_group[g_id])
            gt = int(model.geom_type[g_id])
            if grp == 3:
                pass
            elif grp == 2 and gt != mesh_t:
                pass
            else:
                continue

            sg = self.scene.geoms[self.scene.ngeom]
            mujoco.mjv_initGeom(
                sg,
                gt,
                model.geom_size[g_id].astype(np.float64),
                self._ghost_data.geom_xpos[g_id].astype(np.float64),
                self._ghost_data.geom_xmat[g_id].astype(np.float64),
                color,
            )
            sg.objtype = int(mujoco.mjtObj.mjOBJ_GEOM)
            sg.objid = g_id
            sg.category = decor_cat
            sg.transparent = 1
            sg.emission = 0.35
            sg.specular = 0.0
            sg.shininess = 0.0
            sg.reflectance = 0.0
            self.scene.ngeom += 1

        site_id = mujoco.mj_name2id(
            model, mujoco.mjtObj.mjOBJ_SITE, "attachment_site")
        if site_id >= 0:
            ee_pos = self._ghost_data.site_xpos[site_id]
            ee_mat = self._ghost_data.site_xmat[site_id].reshape(3, 3)
            axis_c = [[1.0, 0.75, 0.2, 0.85],
                      [0.75, 1.0, 0.2, 0.85],
                      [0.2, 0.75, 1.0, 0.85]]
            for ax in range(3):
                if self.scene.ngeom >= self.scene.maxgeom:
                    break
                end = ee_pos + ee_mat[:, ax] * 0.07
                sg = self.scene.geoms[self.scene.ngeom]
                mujoco.mjv_connector(
                    sg, mujoco.mjtGeom.mjGEOM_CAPSULE, 0.003,
                    np.asarray(ee_pos, dtype=np.float64),
                    np.asarray(end, dtype=np.float64))
                sg.rgba[:] = axis_c[ax]
                self.scene.ngeom += 1

    # ==================================================================
    #  路径轨迹可视化 (渐变色+粗胶囊线)
    # ==================================================================

    def _draw_path_markers(self) -> None:
        if not self.path_markers or self.scene is None:
            return
        n = len(self.path_markers)
        identity = np.eye(3).flatten()
        for i, pos in enumerate(self.path_markers):
            if self.scene.ngeom + 2 >= self.scene.maxgeom:
                break
            t = i / max(n - 1, 1)
            color = np.array(
                [0.1, 0.9 * (1 - t), 0.3 + 0.7 * t, 0.75],
                dtype=np.float32)
            r = 0.018 if i == 0 or i == n - 1 else 0.010
            draw_pos = np.asarray(pos, dtype=np.float64).copy()
            draw_pos[2] += 0.006
            mujoco.mjv_initGeom(
                self.scene.geoms[self.scene.ngeom],
                mujoco.mjtGeom.mjGEOM_SPHERE,
                np.array([r, 0, 0]),
                draw_pos,
                identity, color)
            self.scene.ngeom += 1
            if i > 0 and self.scene.ngeom < self.scene.maxgeom:
                prev = np.asarray(self.path_markers[i - 1], dtype=np.float64).copy()
                prev[2] += 0.006
                sg = self.scene.geoms[self.scene.ngeom]
                mujoco.mjv_connector(
                    sg, mujoco.mjtGeom.mjGEOM_CAPSULE, 0.005,
                    prev,
                    draw_pos)
                sg.rgba[:] = [0.1, 0.7 * (1 - t), 0.3 + 0.6 * t, 0.55]
                self.scene.ngeom += 1

    def _draw_site_debug_marker(
        self,
        pos: np.ndarray,
        *,
        color: np.ndarray,
        radius: float,
    ) -> None:
        if self.scene is None or self.scene.ngeom + 4 >= self.scene.maxgeom:
            return
        pos = np.asarray(pos, dtype=np.float64).copy()
        if not np.isfinite(pos).all():
            return
        mujoco.mjv_initGeom(
            self.scene.geoms[self.scene.ngeom],
            mujoco.mjtGeom.mjGEOM_SPHERE,
            np.array([radius, 0.0, 0.0], dtype=np.float64),
            pos,
            np.eye(3, dtype=np.float64).flatten(),
            color,
        )
        self.scene.geoms[self.scene.ngeom].emission = 1.0
        self.scene.ngeom += 1
        axis_len = max(radius * 4.0, 0.06)
        axes = (
            np.array([axis_len, 0.0, 0.0], dtype=np.float64),
            np.array([0.0, axis_len, 0.0], dtype=np.float64),
            np.array([0.0, 0.0, axis_len], dtype=np.float64),
        )
        for axis in axes:
            geom = self.scene.geoms[self.scene.ngeom]
            mujoco.mjv_connector(
                geom,
                mujoco.mjtGeom.mjGEOM_CAPSULE,
                radius * 0.25,
                pos - axis,
                pos + axis,
            )
            geom.rgba[:] = color
            geom.emission = 1.0
            self.scene.ngeom += 1

    def _draw_tool_tcp_site_marker(self) -> None:
        if self.core is None or self.scene is None:
            return
        model = self.core.model
        data = self.core.data
        tool_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "tool_tcp_site")
        attachment_id = mujoco.mj_name2id(
            model,
            mujoco.mjtObj.mjOBJ_SITE,
            "attachment_site",
        )
        if tool_id >= 0:
            self._draw_site_debug_marker(
                data.site_xpos[tool_id],
                color=np.array([1.0, 0.04, 0.02, 0.98], dtype=np.float32),
                radius=0.018,
            )
        if attachment_id >= 0:
            self._draw_site_debug_marker(
                data.site_xpos[attachment_id],
                color=np.array([0.85, 0.15, 1.0, 0.90], dtype=np.float32),
                radius=0.012,
            )
        if tool_id < 0 and attachment_id < 0:
            link6_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "Link_6")
            if link6_id >= 0:
                self._draw_site_debug_marker(
                    data.xpos[link6_id],
                    color=np.array([1.0, 1.0, 0.05, 0.95], dtype=np.float32),
                    radius=0.015,
                )

    def _draw_weld_line_overlay(self) -> None:
        if not self.weld_line_overlay or self.scene is None:
            return
        color = np.array([1.0, 0.72, 0.05, 1.0], dtype=np.float32)
        radius = 0.003
        for line in self.weld_line_overlay:
            points = np.asarray(line, dtype=np.float64)
            for start, end in zip(points[:-1], points[1:]):
                if self.scene.ngeom >= self.scene.maxgeom:
                    return
                if not np.isfinite(start).all() or not np.isfinite(end).all():
                    continue
                if np.linalg.norm(end - start) < 1e-7:
                    continue
                geom = self.scene.geoms[self.scene.ngeom]
                mujoco.mjv_connector(
                    geom,
                    mujoco.mjtGeom.mjGEOM_CAPSULE,
                    radius,
                    start,
                    end,
                )
                geom.rgba[:] = color
                geom.emission = 0.25
                self.scene.ngeom += 1

    def _draw_camera_point_cloud(self) -> None:
        if self.camera_point_cloud_points is None or self.scene is None:
            self._last_point_cloud_drawn = 0
            self._pc_gl.last_render_mode = "none"
            return
        identity = np.eye(3, dtype=np.float64).flatten()
        r, g, b = SIMULATION_POINT_CLOUD_DEFAULT_RGB_01
        default_color = np.array([r, g, b, 1.0], dtype=np.float32)
        radius = float(SIMULATION_POINT_CLOUD_RADIUS_M)
        size = np.array([radius, radius, radius], dtype=np.float64)
        drawn = 0
        for i, point in enumerate(self.camera_point_cloud_points):
            if self.scene.ngeom >= self.scene.maxgeom:
                break
            draw_pos = np.asarray(point, dtype=np.float64).ravel()[:3]
            if not np.isfinite(draw_pos).all():
                continue
            color = default_color
            if self.camera_point_cloud_colors is not None and i < len(self.camera_point_cloud_colors):
                rgb = self.camera_point_cloud_colors[i]
                color = np.array(
                    [float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0],
                    dtype=np.float32,
                )
            mujoco.mjv_initGeom(
                self.scene.geoms[self.scene.ngeom],
                mujoco.mjtGeom.mjGEOM_SPHERE,
                size,
                draw_pos,
                identity,
                color,
            )
            self.scene.ngeom += 1
            drawn += 1
        self._last_point_cloud_drawn = drawn
        self._pc_gl.last_render_mode = "mujoco-spheres"
        self._pc_gl.last_render_error = ""

    # ==================================================================
    #  Interactive Marker (MoveIt-style Gizmo)
    # ==================================================================

    _GIZMO_AXES = [
        np.array([1.0, 0.0, 0.0]),
        np.array([0.0, 1.0, 0.0]),
        np.array([0.0, 0.0, 1.0]),
    ]
    _GIZMO_COLORS = [
        np.array([0.92, 0.18, 0.18, 0.88], dtype=np.float32),
        np.array([0.18, 0.82, 0.18, 0.88], dtype=np.float32),
        np.array([0.25, 0.40, 0.95, 0.88], dtype=np.float32),
    ]
    _GIZMO_HIGHLIGHT = np.array([1.0, 0.85, 0.15, 0.95], dtype=np.float32)
    _GIZMO_NAMES = ["X", "Y", "Z"]

    def _get_ee_site_id(self) -> int:
        if self.core is None:
            return -1
        for site_name in ("tool_tcp_site", "attachment_site"):
            site_id = mujoco.mj_name2id(
                self.core.model,
                mujoco.mjtObj.mjOBJ_SITE,
                site_name,
            )
            if site_id >= 0:
                return site_id
        return -1

    @staticmethod
    def _site_rotmat(data: mujoco.MjData, site_id: int) -> np.ndarray:
        raw = np.asarray(data.site_xmat[site_id], dtype=np.float64)
        if raw.size == 9:
            return raw.reshape(3, 3).copy()
        return (
            np.asarray(data.site_xmat, dtype=np.float64)
            .reshape(-1, 9)[site_id]
            .reshape(3, 3)
            .copy()
        )

    def _workpiece_body_id(self) -> int:
        if self.core is None:
            return -1
        return int(
            mujoco.mj_name2id(
                self.core.model,
                mujoco.mjtObj.mjOBJ_BODY,
                "registered_workpiece",
            )
        )

    def _data_has_blocking_environment_collision(
        self,
        data: mujoco.MjData,
        moving_body_ids: set[int],
    ) -> bool:
        """True when the robot touches the registered workpiece or the scene floor."""
        workpiece_id = self._workpiece_body_id()
        blocking_body_ids = {0}
        if workpiece_id >= 0:
            blocking_body_ids.add(workpiece_id)
        model = self.core.model
        for index in range(int(data.ncon)):
            contact = data.contact[index]
            body1 = int(model.geom_bodyid[int(contact.geom1)])
            body2 = int(model.geom_bodyid[int(contact.geom2)])
            if self._is_ignored_fixture_contact(
                model,
                int(contact.geom1),
                int(contact.geom2),
                body1,
                body2,
            ):
                continue
            if not contact_involves_moving_body(
                body1,
                body2,
                moving_body_ids=moving_body_ids,
            ):
                continue
            if body1 in blocking_body_ids or body2 in blocking_body_ids:
                return True
        return False

    def _check_joint_path_collision(
        self,
        path: list[np.ndarray],
        *,
        samples_per_segment: int = 12,
    ) -> tuple[bool, int]:
        if self.core is None or len(path) < 1:
            return False, 0
        core = self.core
        data = mujoco.MjData(core.model)
        collision_samples = 0
        checked_samples = 0
        off = core.qpos_offset
        n = core.num_joints
        moving_body_ids = self._moving_body_ids()
        data.qpos[:] = core.data.qpos
        data.qvel[:] = 0.0
        mujoco.mj_forward(core.model, data)
        ignored_pairs = self._relevant_contact_pairs(data, moving_body_ids)
        for index, q in enumerate(path):
            candidates = [q]
            if index > 0:
                prev = path[index - 1]
                candidates = [
                    (1.0 - t) * prev + t * q
                    for t in np.linspace(
                        0.0,
                        1.0,
                        max(samples_per_segment, 2),
                        endpoint=True,
                    )[1:]
                ]
            for candidate in candidates:
                data.qpos[:] = core.data.qpos
                data.qvel[:] = 0.0
                data.qpos[off : off + n] = candidate
                mujoco.mj_forward(core.model, data)
                checked_samples += 1
                if self._data_has_relevant_collision(
                    data,
                    moving_body_ids,
                    ignored_pairs,
                ):
                    collision_samples += 1
        return collision_samples > 0, checked_samples

    def _moving_body_ids(self) -> set[int]:
        if self.core is None:
            return set()
        model = self.core.model
        roots: set[int] = set()
        for dof_index in range(self.core.qpos_offset, self.core.qpos_offset + self.core.num_joints):
            if 0 <= dof_index < model.nv:
                joint_id = int(model.dof_jntid[dof_index])
                if 0 <= joint_id < model.njnt:
                    roots.add(int(model.jnt_bodyid[joint_id]))
        moving = set(roots)
        changed = True
        while changed:
            changed = False
            for body_id in range(1, model.nbody):
                parent_id = int(model.body_parentid[body_id])
                if parent_id in moving and body_id not in moving:
                    moving.add(body_id)
                    changed = True
        return moving

    def _data_has_relevant_collision(
        self,
        data: mujoco.MjData,
        moving_body_ids: set[int],
        ignored_pairs: set[tuple[int, int]] | None = None,
    ) -> bool:
        if self.core is None or not moving_body_ids:
            return False
        ignored = ignored_pairs or set()
        model = self.core.model
        for index in range(int(data.ncon)):
            contact = data.contact[index]
            geom1 = int(contact.geom1)
            geom2 = int(contact.geom2)
            body1 = int(model.geom_bodyid[geom1])
            body2 = int(model.geom_bodyid[geom2])
            pair = normalize_contact_pair(body1, body2)
            if pair in ignored:
                continue
            if self._is_ignored_fixture_contact(model, geom1, geom2, body1, body2):
                continue
            if contact_involves_moving_body(
                body1,
                body2,
                moving_body_ids=moving_body_ids,
            ):
                info = self._weld_contact_info(
                    model,
                    geom1,
                    geom2,
                    body1,
                    body2,
                    float(contact.dist),
                )
                if classify_weld_contact(info).blocks_motion:
                    return True
        return False

    def _relevant_collision_descriptions(
        self,
        data: mujoco.MjData,
        moving_body_ids: set[int],
        ignored_pairs: set[tuple[int, int]] | None = None,
        *,
        limit: int = 4,
    ) -> list[str]:
        if self.core is None or not moving_body_ids:
            return []
        ignored = ignored_pairs or set()
        model = self.core.model
        descriptions: list[str] = []
        for index in range(int(data.ncon)):
            contact = data.contact[index]
            geom1 = int(contact.geom1)
            geom2 = int(contact.geom2)
            body1 = int(model.geom_bodyid[geom1])
            body2 = int(model.geom_bodyid[geom2])
            pair = normalize_contact_pair(body1, body2)
            if pair in ignored:
                continue
            if self._is_ignored_fixture_contact(model, geom1, geom2, body1, body2):
                continue
            if not contact_involves_moving_body(
                body1,
                body2,
                moving_body_ids=moving_body_ids,
            ):
                continue
            info = self._weld_contact_info(
                model,
                geom1,
                geom2,
                body1,
                body2,
                float(contact.dist),
            )
            decision = classify_weld_contact(info)
            if not decision.blocks_motion:
                continue
            descriptions.append(
                format_contact_pair(
                    body1_name=info.body1_name,
                    geom1_name=info.geom1_name,
                    body2_name=info.body2_name,
                    geom2_name=info.geom2_name,
                    distance=float(contact.dist),
                )
                + f" [{decision.category}]"
            )
            if len(descriptions) >= max(int(limit), 1):
                break
        return descriptions

    def _weld_contact_info(
        self,
        model: mujoco.MjModel,
        geom1: int,
        geom2: int,
        body1: int,
        body2: int,
        distance_m: float,
    ) -> WeldContactInfo:
        body1_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, body1) or (
            "world" if int(body1) == 0 else f"body{body1}"
        )
        body2_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, body2) or (
            "world" if int(body2) == 0 else f"body{body2}"
        )
        geom1_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, geom1) or f"geom{geom1}"
        geom2_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, geom2) or f"geom{geom2}"
        return WeldContactInfo(
            body1_name=body1_name,
            geom1_name=geom1_name,
            body2_name=body2_name,
            geom2_name=geom2_name,
            distance_m=float(distance_m),
        )

    def _is_ignored_fixture_contact(
        self,
        model: mujoco.MjModel,
        geom1: int,
        geom2: int,
        body1: int,
        body2: int,
    ) -> bool:
        body1_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, body1) or (
            "world" if int(body1) == 0 else f"body{body1}"
        )
        body2_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, body2) or (
            "world" if int(body2) == 0 else f"body{body2}"
        )
        geom1_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, geom1) or f"geom{geom1}"
        geom2_name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, geom2) or f"geom{geom2}"
        if is_scene_floor_contact(
            body1_name=body1_name,
            geom1_name=geom1_name,
            body2_name=body2_name,
            geom2_name=geom2_name,
        ):
            return True
        return is_robot_fixture_contact(
            body1_name=body1_name,
            body2_name=body2_name,
        )

    def _joint_state_collision_summary(self, q: np.ndarray) -> str:
        if self.core is None:
            return ""
        core = self.core
        moving_body_ids = self._moving_body_ids()
        data = mujoco.MjData(core.model)
        data.qpos[:] = core.data.qpos
        data.qvel[:] = 0.0
        mujoco.mj_forward(core.model, data)
        ignored_pairs = self._relevant_contact_pairs(data, moving_body_ids)

        data.qpos[:] = core.data.qpos
        data.qvel[:] = 0.0
        data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints] = np.asarray(
            q,
            dtype=np.float64,
        )
        mujoco.mj_forward(core.model, data)
        descriptions = self._relevant_collision_descriptions(
            data,
            moving_body_ids,
            ignored_pairs,
        )
        return "; ".join(descriptions)

    def _relevant_contact_pairs(
        self,
        data: mujoco.MjData,
        moving_body_ids: set[int],
    ) -> set[tuple[int, int]]:
        if self.core is None or not moving_body_ids:
            return set()
        model = self.core.model
        pairs: set[tuple[int, int]] = set()
        for index in range(int(data.ncon)):
            contact = data.contact[index]
            body1 = int(model.geom_bodyid[int(contact.geom1)])
            body2 = int(model.geom_bodyid[int(contact.geom2)])
            if contact_involves_moving_body(
                body1,
                body2,
                moving_body_ids=moving_body_ids,
            ):
                pairs.add(normalize_contact_pair(body1, body2))
        return pairs

    def _joint_state_in_collision(self, q: np.ndarray) -> bool:
        if self.core is None:
            return False
        core = self.core
        data = mujoco.MjData(core.model)
        data.qpos[:] = core.data.qpos
        data.qvel[:] = 0.0
        data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints] = q
        mujoco.mj_forward(core.model, data)
        moving_body_ids = self._moving_body_ids()
        ignored_pairs = self._relevant_contact_pairs(data, moving_body_ids)
        return self._data_has_relevant_collision(data, moving_body_ids, ignored_pairs)

    def _make_joint_collision_fn(
        self,
        *,
        strict: bool = False,
    ) -> Callable[[np.ndarray], bool]:
        if self.core is None:
            return lambda _q: False
        core = self.core
        data = mujoco.MjData(core.model)
        base_qpos = core.data.qpos.copy()
        moving_body_ids = self._moving_body_ids()
        data.qpos[:] = base_qpos
        data.qvel[:] = 0.0
        mujoco.mj_forward(core.model, data)
        ignored_pairs: set[tuple[int, int]] = set()
        if not strict:
            ignored_pairs = self._relevant_contact_pairs(data, moving_body_ids)

        def collision(q: np.ndarray) -> bool:
            data.qpos[:] = base_qpos
            data.qvel[:] = 0.0
            data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints] = q
            mujoco.mj_forward(core.model, data)
            return self._data_has_relevant_collision(data, moving_body_ids, ignored_pairs)

        return collision

    def _weld_pose_state_is_acceptable(
        self,
        data: mujoco.MjData,
        q: np.ndarray,
        *,
        collision_fn: Callable[[np.ndarray], bool] | None,
        moving_body_ids: set[int],
    ) -> bool:
        if collision_fn is not None and collision_fn(q):
            return False
        return not self._data_has_blocking_environment_collision(data, moving_body_ids)

    def _solve_weld_motion_segment(
        self,
        data: mujoco.MjData,
        *,
        site_id: int,
        segment: WeldMotionSegment,
        target_rotmat: np.ndarray,
        pose_guide: WeldPoseGuide | None = None,
        tcp_clearance_m: float = 0.0,
        tcp_clearance_extra_offsets_m: tuple[float, ...] = (0.0,),
        approach_retreat_extra_offsets_m: tuple[float, ...] = (0.0,),
        tangent_tilt_degrees: tuple[float, ...] = (),
        tool_roll_degrees: tuple[float, ...] = (),
        joint_limits: np.ndarray | None = None,
        collision_fn: Callable[[np.ndarray], bool] | None = None,
        solved_rotmats_out: list[np.ndarray] | None = None,
    ) -> tuple[bool, list[np.ndarray], int, int, int, int, str]:
        if self.core is None:
            return False, [], 0, 0, 0, 0, "仿真未初始化"
        core = self.core
        ik_joint_limits = (
            np.asarray(joint_limits, dtype=np.float64)
            if joint_limits is not None
            else core.joint_limits
        )
        path: list[np.ndarray] = []
        pose_success = 0
        position_fallback = 0
        weld_guided_pose_points = 0
        weld_adaptive_pose_points = 0
        previous_rotmat: np.ndarray | None = None
        for index, target in enumerate(segment.points_m):
            target_pos = np.asarray(target, dtype=np.float64)
            point_rotmat = target_rotmat
            rotmat_candidates: list[np.ndarray] = []
            nominal_rotmat: np.ndarray | None = None
            if segment.fixed_rotmat is not None:
                point_rotmat = np.asarray(segment.fixed_rotmat, dtype=np.float64)
                rotmat_candidates = [point_rotmat]
            elif pose_guide is not None and segment.kind == "weld" and len(segment.points_m) >= 2:
                tangent = segment_tangent_at(segment.points_m, index)
                if tangent is None:
                    return (
                        False,
                        path,
                        pose_success,
                        position_fallback,
                        weld_guided_pose_points,
                        0,
                        f"{segment.name} 第 {index + 1}/{len(segment.points_m)} 个点焊缝切向无效",
                    )
                preferred_standoff = np.asarray(data.site_xpos[site_id], dtype=np.float64) - target_pos
                rotmat_candidates = list(
                    iter_adaptive_weld_rotmat_candidates(
                        seam_tangent_m=tangent,
                        pose_guide=pose_guide,
                        reference_rotmat=target_rotmat,
                        previous_rotmat=previous_rotmat,
                        preferred_standoff_m=preferred_standoff,
                        tangent_tilt_degrees=tangent_tilt_degrees,
                        tool_roll_degrees=tool_roll_degrees,
                    )
                )
                if not rotmat_candidates:
                    reason = weld_pose_guide_unusable_reason(pose_guide)
                    return (
                        False,
                        path,
                        pose_success,
                        position_fallback,
                        weld_guided_pose_points,
                        0,
                        (
                            f"{segment.name} 第 {index + 1}/{len(segment.points_m)} 个点焊接姿态计算失败："
                            f"{reason or '角平分方向不可用'}"
                        ),
                    )
                nominal_rotmat = rotmat_candidates[0]
            else:
                rotmat_candidates = [point_rotmat]
            seam_point = np.asarray(target_pos, dtype=np.float64).copy()
            moving_body_ids = self._moving_body_ids()
            if segment.kind == "weld" and tcp_clearance_m > 0.0:
                clearance_attempts = np.asarray(tcp_clearance_extra_offsets_m, dtype=np.float64)
            elif segment.kind == "move" and segment.fixed_rotmat is not None:
                clearance_attempts = np.asarray(approach_retreat_extra_offsets_m, dtype=np.float64)
            else:
                clearance_attempts = np.array([0.0], dtype=np.float64)
            ok = False
            used_pose_ik = False
            solved_q: np.ndarray | None = None
            chosen_rotmat = rotmat_candidates[0]
            seed_qpos = data.qpos.copy()
            seed_joints = np.asarray(
                seed_qpos[core.qpos_offset : core.qpos_offset + core.num_joints],
                dtype=np.float64,
            ).copy()
            preferred_side = (
                preferred_standoff
                if pose_guide is not None and segment.kind == "weld" and "preferred_standoff" in locals()
                else None
            )
            feasible_solutions: list[tuple[np.ndarray, np.ndarray, bool, float]] = []
            last_collision_summary = ""
            for candidate_rotmat in rotmat_candidates:
                for extra_clearance in clearance_attempts:
                    data.qpos[:] = seed_qpos
                    mujoco.mj_forward(core.model, data)
                    if segment.kind == "weld" and tcp_clearance_m > 0.0:
                        target_pos = weld_tcp_target_position_m(
                            seam_point,
                            candidate_rotmat,
                            target_rotmat,
                            float(tcp_clearance_m) + float(extra_clearance),
                        )
                    elif segment.kind == "move" and segment.fixed_rotmat is not None:
                        target_pos = next(
                            iter_standoff_target_positions(
                                seam_point,
                                candidate_rotmat,
                                target_rotmat,
                                extra_offsets_m=(float(extra_clearance),),
                            )
                        )
                    else:
                        target_pos = seam_point
                    ok = False
                    used_pose_ik = False
                    if has_pose_ik_support() and core.num_joints >= 6:
                        try:
                            ok = solve_site_pose_ik(
                                core.model,
                                data,
                                site_id=site_id,
                                target_pos_m=target_pos,
                                target_rotmat=candidate_rotmat,
                                qpos_offset=core.qpos_offset,
                                qvel_offset=core.qvel_offset,
                                num_joints=core.num_joints,
                                joint_limits=ik_joint_limits,
                                max_iter=70,
                                pos_tol=4e-4,
                                rot_tol=8e-3,
                            )
                        except Exception:  # noqa: BLE001
                            ok = False
                        used_pose_ik = ok
                    if not ok and segment_allows_position_fallback(segment):
                        ok = solve_site_position_ik(
                            core.model,
                            data,
                            site_id=site_id,
                            target_pos_m=target_pos,
                            qpos_offset=core.qpos_offset,
                            qvel_offset=core.qvel_offset,
                            num_joints=core.num_joints,
                            joint_limits=ik_joint_limits,
                            max_iter=65,
                            pos_tol=4e-4,
                        )
                    if not ok:
                        continue
                    candidate_q = np.asarray(
                        data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints],
                        dtype=np.float64,
                    ).copy()
                    if segment.kind == "weld":
                        if not self._weld_pose_state_is_acceptable(
                            data,
                            candidate_q,
                            collision_fn=collision_fn,
                            moving_body_ids=moving_body_ids,
                        ):
                            last_collision_summary = self._joint_state_collision_summary(candidate_q)
                            if not last_collision_summary:
                                last_collision_summary = "; ".join(
                                    self._relevant_collision_descriptions(data, moving_body_ids)
                                )
                            ok = False
                            continue
                    elif collision_fn is not None and collision_fn(candidate_q):
                        last_collision_summary = self._joint_state_collision_summary(candidate_q)
                        ok = False
                        continue
                    side_score = 0.0
                    if preferred_side is not None:
                        preferred_norm = float(np.linalg.norm(preferred_side))
                        if preferred_norm > 1e-9:
                            side_score = float(
                                np.dot(
                                    weld_standoff_direction(candidate_rotmat),
                                    preferred_side / preferred_norm,
                                )
                            )
                    feasible_solutions.append(
                        (candidate_q.copy(), candidate_rotmat.copy(), used_pose_ik, side_score)
                    )
            if feasible_solutions:
                front_side_solutions = [
                    item for item in feasible_solutions if item[3] >= -1e-6
                ]
                selectable_solutions = front_side_solutions or feasible_solutions
                selected_q = choose_joint_solution_by_continuity(
                    seed_joints,
                    [item[0] for item in selectable_solutions],
                    joint_limits=ik_joint_limits,
                )
                if selected_q is not None:
                    for candidate_q, candidate_rotmat, candidate_used_pose_ik, _side_score in selectable_solutions:
                        candidate_unwrapped = unwrap_joint_solution_near_reference(
                            seed_joints,
                            candidate_q,
                            joint_limits=ik_joint_limits,
                        )
                        if np.allclose(candidate_unwrapped, selected_q, atol=1e-9):
                            solved_q = selected_q.copy()
                            chosen_rotmat = candidate_rotmat
                            used_pose_ik = candidate_used_pose_ik
                            ok = True
                            break
                    if not ok:
                        solved_q = selected_q.copy()
                        chosen_rotmat = selectable_solutions[0][1]
                        used_pose_ik = selectable_solutions[0][2]
                        ok = True
            if ok and solved_q is not None:
                data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints] = solved_q
                mujoco.mj_forward(core.model, data)
                point_rotmat = chosen_rotmat
                if used_pose_ik:
                    pose_success += 1
                else:
                    position_fallback += 1
                if (
                    pose_guide is not None
                    and segment.kind == "weld"
                    and nominal_rotmat is not None
                    and rotmat_signature(point_rotmat) != rotmat_signature(nominal_rotmat)
                ):
                    weld_adaptive_pose_points += 1
                weld_guided_pose_points += 1
                if solved_rotmats_out is not None:
                    solved_rotmats_out.append(point_rotmat.copy())
                if segment.kind == "weld":
                    previous_rotmat = point_rotmat.copy()
            if not ok:
                if segment.kind != "weld":
                    failure_message = (
                        f"{segment.name} 第 {index + 1}/{len(segment.points_m)} 个点 IK 求解失败"
                    )
                else:
                    failure_message = (
                        f"{segment.name} 第 {index + 1}/{len(segment.points_m)} 个点"
                        "无法找到满足姿态约束且无碰撞的 TCP 位姿"
                    )
                    if last_collision_summary:
                        failure_message += f"，最近碰撞：{last_collision_summary}"
                return (
                    False,
                    path,
                    pose_success,
                    position_fallback,
                    weld_guided_pose_points,
                    weld_adaptive_pose_points,
                    failure_message,
                )
            path.append(solved_q.copy())
        return (
            True,
            path,
            pose_success,
            position_fallback,
            weld_guided_pose_points,
            weld_adaptive_pose_points,
            "",
        )

    def run_weld_line_preview(
        self,
        line_m: np.ndarray,
        pose_guide: WeldPoseGuide | None = None,
    ) -> tuple[bool, str]:
        if self.core is None:
            return False, "尚未加载机器人，无法执行焊缝仿真"
        site_id = self._get_ee_site_id()
        if site_id < 0:
            return False, "当前模型没有可用于 IK 的 TCP site"
        if pose_guide is None:
            return False, "缺少焊接姿态数据，无法生成工艺焊缝路径。请先加载含两面法向的焊缝任务。"

        core = self.core
        model = core.model
        runtime_config = WeldPathRuntimeConfig()
        execution_joint_limits = merge_sim_and_real_joint_limits(core.joint_limits)
        photo_q = np.asarray(
            core.data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints],
            dtype=np.float64,
        ).copy()
        template_rotmat = self._site_rotmat(core.data, site_id)
        plan = build_weld_motion_waypoints(
            line_m,
            spacing_m=runtime_config.weld_spacing_m,
            max_weld_points=runtime_config.max_weld_points,
            approach_offset_m=runtime_config.approach_offset_m,
        )
        if plan.error:
            return False, plan.error
        weld_segment = next(
            (segment for segment in plan.segments if segment.kind == "weld"),
            None,
        )
        if pose_guide is not None:
            if not weld_pose_guide_is_usable(pose_guide):
                reason = weld_pose_guide_unusable_reason(pose_guide)
                return False, f"焊接姿态无效，已停止仿真：{reason or '角平分方向不可用'}"
            if weld_segment is None or len(weld_segment.points_m) < 2:
                return False, "焊缝点位不足，无法验证焊接姿态"
            start_tangent = segment_tangent_at(weld_segment.points_m, 0)
            if start_tangent is None:
                return False, "焊缝点位不足，无法计算焊接切向"
            if not list(
                iter_adaptive_weld_rotmat_candidates(
                    seam_tangent_m=start_tangent,
                    pose_guide=pose_guide,
                    reference_rotmat=template_rotmat,
                    tangent_tilt_degrees=runtime_config.tangent_tilt_degrees,
                    tool_roll_degrees=runtime_config.tool_roll_degrees,
                )
            ):
                reason = weld_pose_guide_unusable_reason(pose_guide)
                return False, (
                    "焊接姿态无法应用到该焊缝路径，已停止仿真："
                    f"{reason or '角平分方向不可用'}"
                )
        plan_data = mujoco.MjData(model)
        plan_data.qpos[:] = core.data.qpos
        plan_data.qvel[:] = 0.0
        mujoco.mj_forward(model, plan_data)

        path: list[np.ndarray] = [photo_q]
        segment_summaries: list[str] = []
        connection_summaries: list[str] = []
        collision_fn = self._make_joint_collision_fn(strict=True)
        approach_q: np.ndarray | None = None
        retreat_q: np.ndarray | None = None
        pose_success_total = 0
        position_fallback_total = 0
        weld_guided_pose_total = 0
        weld_adaptive_pose_total = 0
        weld_rotmats: list[np.ndarray] = []

        if weld_segment is not None:
            ok, weld_path, pose_success, fallback_count, guided_count, adaptive_count, error = (
                self._solve_weld_motion_segment(
                    plan_data,
                    site_id=site_id,
                    segment=weld_segment,
                    target_rotmat=template_rotmat,
                    pose_guide=pose_guide,
                    tcp_clearance_m=runtime_config.tcp_clearance_m,
                    tcp_clearance_extra_offsets_m=runtime_config.tcp_clearance_extra_offsets_m,
                    approach_retreat_extra_offsets_m=runtime_config.approach_retreat_extra_offsets_m,
                    tangent_tilt_degrees=runtime_config.tangent_tilt_degrees,
                    tool_roll_degrees=runtime_config.tool_roll_degrees,
                    joint_limits=execution_joint_limits,
                    collision_fn=collision_fn,
                    solved_rotmats_out=weld_rotmats,
                )
            )
            if not ok:
                return False, error
            if pose_guide is not None and len(weld_rotmats) >= 2:
                plan = apply_weld_endpoint_poses_to_plan(
                    plan,
                    start_rotmat=weld_rotmats[0],
                    end_rotmat=weld_rotmats[-1],
                    reference_rotmat=template_rotmat,
                    approach_offset_m=runtime_config.approach_offset_m,
                    tcp_clearance_m=runtime_config.tcp_clearance_m,
                )
            pose_success_total += pose_success
            position_fallback_total += fallback_count
            weld_guided_pose_total += guided_count
            weld_adaptive_pose_total += adaptive_count
            segment_summaries.append(f"{weld_segment.name}:{len(weld_path)}点")

        for segment in plan.segments:
            if segment.kind == "weld":
                if weld_segment is not None and weld_path:
                    connected = connect_joint_waypoints(
                        path[-1],
                        weld_path,
                        segment_name=segment.name,
                        collision_fn=collision_fn,
                        joint_limits=execution_joint_limits,
                    )
                    if not connected.success:
                        return False, f"{segment.name} 避障规划失败：{connected.message}"
                    path.extend(connected.path[1:])
                    connection_summaries.extend(connected.summaries)
                continue
            ok, segment_path, pose_success, fallback_count, guided_count, adaptive_count, error = (
                self._solve_weld_motion_segment(
                    plan_data,
                    site_id=site_id,
                    segment=segment,
                    target_rotmat=template_rotmat,
                    pose_guide=pose_guide,
                    tcp_clearance_m=runtime_config.tcp_clearance_m,
                    tcp_clearance_extra_offsets_m=runtime_config.tcp_clearance_extra_offsets_m,
                    approach_retreat_extra_offsets_m=runtime_config.approach_retreat_extra_offsets_m,
                    tangent_tilt_degrees=runtime_config.tangent_tilt_degrees,
                    tool_roll_degrees=runtime_config.tool_roll_degrees,
                    joint_limits=execution_joint_limits,
                    collision_fn=collision_fn,
                )
            )
            if not ok:
                return False, error
            if segment.kind == "move":
                if segment.name == "photo_to_weld_start_approach" and segment_path:
                    approach_q = segment_path[-1]
                if segment.name == "weld_end_retreat_to_photo" and segment_path:
                    retreat_q = segment_path[segment_verification_index(segment)]
                allow_start_collision = segment.name in {
                    "photo_to_weld_start_approach",
                }
                connected = connect_joint_waypoints(
                    path[-1],
                    segment_path,
                    segment_name=segment.name,
                    collision_fn=collision_fn,
                    joint_limits=execution_joint_limits,
                    allow_start_collision=allow_start_collision,
                )
                if not connected.success:
                    return False, f"{segment.name} 避障规划失败：{connected.message}"
                path.extend(connected.path[1:])
                connection_summaries.extend(connected.summaries)
            pose_success_total += pose_success
            position_fallback_total += fallback_count
            weld_guided_pose_total += guided_count
            weld_adaptive_pose_total += adaptive_count
            segment_summaries.append(
                f"{segment.name}:{len(segment_path)}点"
            )
        return_connection = plan_joint_connection(
            path[-1],
            photo_q,
            collision_fn=collision_fn,
            joint_limits=execution_joint_limits,
            allow_start_collision=True,
        )
        if not return_connection.success:
            return False, f"return_to_photo 避障规划失败：{return_connection.message}"
        path.extend(return_connection.path[1:])
        connection_summaries.append(
            f"return_to_photo:{return_connection.method}/{len(return_connection.path)}点"
        )

        if len(path) < 2:
            return False, "轨迹点不足，无法执行焊缝仿真"

        verify_data = mujoco.MjData(model)
        verify_data.qvel[:] = 0.0
        verify_data.qpos[:] = core.data.qpos
        verify_data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints] = (
            approach_q if approach_q is not None else path[1]
        )
        mujoco.mj_forward(model, verify_data)
        start_site = np.asarray(verify_data.site_xpos[site_id], dtype=np.float64).copy()
        verify_data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints] = (
            retreat_q if retreat_q is not None else path[-2]
        )
        mujoco.mj_forward(model, verify_data)
        end_site = np.asarray(verify_data.site_xpos[site_id], dtype=np.float64).copy()
        start_err_mm = float(np.linalg.norm(start_site - plan.segments[0].points_m[-1]) * 1000.0)
        end_segment = plan.segments[-1]
        end_target = end_segment.points_m[segment_verification_index(end_segment)]
        end_err_mm = float(np.linalg.norm(end_site - end_target) * 1000.0)
        has_collision, checked_collision_samples = self._check_joint_path_collision(path)
        if has_collision:
            return (
                False,
                "焊缝路径与工件/地面/自身发生碰撞，已停止执行："
                f"避障连接={'; '.join(connection_summaries)}，"
                f"碰撞抽检=有碰撞({checked_collision_samples}点)。"
                "请调整焊接姿态、TCP 间隙或接近/退离距离。",
            )
        collision_note = f"碰撞抽检=无碰撞({checked_collision_samples}点)"

        core.data.qpos[core.qpos_offset : core.qpos_offset + core.num_joints] = path[0]
        core.data.qvel[core.qvel_offset : core.qvel_offset + core.num_joints] = 0.0
        if core.position_actuators:
            core.data.ctrl[: core.num_joints] = path[0]
        mujoco.mj_forward(model, core.data)
        core.path_scenario.set_path(path)
        core.control_state.manual_targets[:] = path[0]
        core.control_state.paused = False
        core.set_scenario("path")
        self.path_markers = []
        self.set_weld_line_overlay([plan.sampled_weld_m])
        self.update()
        start_mm = plan.sampled_weld_m[0] * 1000.0
        end_mm = plan.sampled_weld_m[-1] * 1000.0
        if pose_guide is not None:
            if weld_adaptive_pose_total > 0:
                pose_label = (
                    f"角平分姿态+前进角(自适应{weld_adaptive_pose_total}/"
                    f"{weld_guided_pose_total}点)"
                )
            else:
                pose_label = f"角平分姿态+前进角(焊接段{weld_guided_pose_total}点)"
        else:
            pose_label = "当前tool_tcp_site模板"
        return (
            True,
            "完整焊缝路径已生成："
            f"{len(path)} 个路径点，"
            f"分段={'; '.join(segment_summaries)}，"
            f"目标起点=({start_mm[0]:.2f}, {start_mm[1]:.2f}, {start_mm[2]:.2f}) mm，"
            f"目标终点=({end_mm[0]:.2f}, {end_mm[1]:.2f}, {end_mm[2]:.2f}) mm，"
            f"焊接姿态={pose_label}，"
            f"焊缝TCP间隙={runtime_config.tcp_clearance_m * 1000.0:.1f} mm，"
            f"姿态IK={pose_success_total}点 / 位置回退={position_fallback_total}点，"
            f"避障连接={'; '.join(connection_summaries)}，"
            f"接近/退离IK误差={start_err_mm:.3f}/{end_err_mm:.3f} mm，"
            f"{collision_note}",
        )

    def _get_ee_pos(self) -> np.ndarray | None:
        sid = self._get_ee_site_id()
        if sid < 0 or self.core is None:
            return None
        return self.core.data.site_xpos[sid].copy()

    def _get_drag_ee_pos(self) -> np.ndarray | None:
        """返回当前拖拽目标的 TCP 位置（终点模式用虚拟机器人，起点模式用真实机器人）。"""
        if self.drag_mode == "goal" and self._goal_drag_data is not None:
            sid = self._get_ee_site_id()
            if sid < 0 or self.core is None:
                return None
            return self._goal_drag_data.site_xpos[sid].copy()
        return self._get_ee_pos()

    def _gizmo_length(self) -> float:
        return max(0.06, self.camera.distance * 0.07) if self.camera else 0.1

    def _draw_gizmo(self) -> None:
        if self.drag_mode is None or self.core is None or self.scene is None:
            return
        ee = self._get_drag_ee_pos()
        if ee is None:
            return
        gl = self._gizmo_length()
        shaft_r = gl * 0.04
        head_r = gl * 0.12
        head_l = gl * 0.22
        for ax_i in range(3):
            if self.scene.ngeom + 3 >= self.scene.maxgeom:
                break
            axis = self._GIZMO_AXES[ax_i]
            tip = ee + axis * gl
            head_base = ee + axis * (gl - head_l)
            active = (ax_i == self._drag_axis or ax_i == self._gizmo_hover_axis)
            color = self._GIZMO_HIGHLIGHT if active else self._GIZMO_COLORS[ax_i]
            w = shaft_r * (1.6 if active else 1.0)
            sg = self.scene.geoms[self.scene.ngeom]
            mujoco.mjv_connector(
                sg, mujoco.mjtGeom.mjGEOM_CAPSULE, w,
                np.asarray(ee, dtype=np.float64),
                np.asarray(head_base, dtype=np.float64))
            sg.rgba[:] = color
            self.scene.ngeom += 1
            sg2 = self.scene.geoms[self.scene.ngeom]
            mujoco.mjv_connector(
                sg2, mujoco.mjtGeom.mjGEOM_CYLINDER, head_r,
                np.asarray(head_base, dtype=np.float64),
                np.asarray(tip, dtype=np.float64))
            sg2.rgba[:] = color
            self.scene.ngeom += 1
        if self.scene.ngeom < self.scene.maxgeom:
            mujoco.mjv_initGeom(
                self.scene.geoms[self.scene.ngeom],
                mujoco.mjtGeom.mjGEOM_SPHERE,
                np.array([shaft_r * 2.5, 0, 0]),
                np.asarray(ee, dtype=np.float64),
                np.eye(3).flatten(),
                np.array([0.75, 0.75, 0.75, 0.65], dtype=np.float32))
            self.scene.ngeom += 1

    # ------------------------------------------------------------------
    #  3D → 2D 投影 & Gizmo 碰撞检测
    # ------------------------------------------------------------------

    def _project_3d_to_screen(self, point_3d) -> np.ndarray | None:
        if self.camera is None or self.core is None:
            return None
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return None
        az = np.radians(self.camera.azimuth)
        el = np.radians(self.camera.elevation)
        cam_pos = np.array(self.camera.lookat) + self.camera.distance * np.array([
            np.cos(el) * np.cos(az),
            np.cos(el) * np.sin(az),
            np.sin(el)])
        fwd = np.array(self.camera.lookat) - cam_pos
        fn = np.linalg.norm(fwd)
        if fn < 1e-10:
            return None
        fwd /= fn
        world_up = np.array([0.0, 0.0, 1.0])
        right = np.cross(fwd, world_up)
        rn = np.linalg.norm(right)
        if rn < 1e-6:
            right = np.array([1.0, 0.0, 0.0])
        else:
            right /= rn
        up = np.cross(right, fwd)
        v = point_3d - cam_pos
        depth = np.dot(v, fwd)
        if depth <= 1e-6:
            return None
        fovy = self.core.model.vis.global_.fovy
        tan_fov = np.tan(np.radians(fovy / 2))
        aspect = w / max(h, 1)
        ndcx = np.dot(v, right) / (depth * tan_fov * aspect)
        ndcy = np.dot(v, up) / (depth * tan_fov)
        sx = (ndcx + 1.0) * 0.5 * w
        sy = (1.0 - ndcy) * 0.5 * h
        return np.array([sx, sy])

    @staticmethod
    def _point_to_seg_dist_2d(p, a, b) -> float:
        ab = b - a
        ab2 = np.dot(ab, ab)
        if ab2 < 1e-12:
            return float(np.linalg.norm(p - a))
        t = max(0.0, min(1.0, np.dot(p - a, ab) / ab2))
        proj = a + t * ab
        return float(np.linalg.norm(p - proj))

    def _hit_test_gizmo(self, mouse_pos) -> int:
        ee = self._get_drag_ee_pos()
        if ee is None:
            return -1
        gl = self._gizmo_length()
        origin_s = self._project_3d_to_screen(ee)
        if origin_s is None:
            return -1
        mx = np.array([mouse_pos.x(), mouse_pos.y()])
        threshold = 18.0
        best_ax, best_d = -1, threshold
        for i in range(3):
            tip = ee + self._GIZMO_AXES[i] * gl
            tip_s = self._project_3d_to_screen(tip)
            if tip_s is None:
                continue
            d = self._point_to_seg_dist_2d(mx, origin_s, tip_s)
            if d < best_d:
                best_d = d
                best_ax = i
        return best_ax

    # ==================================================================
    #  IK 拖拽 (TCP Drag) — MoveIt 风格
    # ==================================================================

    def set_drag_mode(self, mode: str | None) -> None:
        if mode is not None and self.core is not None:
            self._was_paused_before_drag = self.core.control_state.paused
            self.core.control_state.paused = True
            self.core.set_scenario("manual")
            if mode == "goal":
                self._goal_drag_data = mujoco.MjData(self.core.model)
                self._goal_drag_data.qpos[:] = self.core.data.qpos[:]
                mujoco.mj_forward(self.core.model, self._goal_drag_data)
                off = self.core.qpos_offset
                n = self.core.num_joints
                self.goal_ghost_config = self.core.data.qpos[off:off + n].copy()
        elif mode is None and self.core is not None:
            if not self._was_paused_before_drag:
                self.core.control_state.paused = False
            self._goal_drag_data = None
        self.drag_mode = mode
        self._drag_axis = -1
        self._gizmo_hover_axis = -1
        self._ik_target = None
        self._last_mouse_pos = None

    def _get_cam_vectors(self):
        az = np.radians(self.camera.azimuth)
        el = np.radians(self.camera.elevation)
        fwd = np.array([np.cos(el) * np.cos(az),
                         np.cos(el) * np.sin(az),
                         np.sin(el)])
        world_up = np.array([0.0, 0.0, 1.0])
        right = np.cross(fwd, world_up)
        rn = np.linalg.norm(right)
        right = right / rn if rn > 1e-6 else np.array([1.0, 0.0, 0.0])
        up = np.cross(right, fwd)
        up /= np.linalg.norm(up)
        fovy = self.core.model.vis.global_.fovy if self.core else 45.0
        scale = (2.0 * self.camera.distance
                 * np.tan(np.radians(fovy / 2))
                 / max(self.height(), 1))
        return right, up, scale

    def _start_tcp_drag(self, mouse_pos) -> None:
        if self.core is None:
            return
        ee = self._get_drag_ee_pos()
        if ee is None:
            return
        self._drag_axis = self._hit_test_gizmo(mouse_pos)
        if self.drag_mode == "goal" and self._goal_drag_data is not None:
            mujoco.mj_forward(self.core.model, self._goal_drag_data)
        else:
            mujoco.mj_forward(self.core.model, self.core.data)
        self._ik_target = self._get_drag_ee_pos()
        self._last_mouse_pos = mouse_pos

    def _update_tcp_drag(self, mouse_pos) -> None:
        if self._ik_target is None or self._last_mouse_pos is None:
            return
        mdx = mouse_pos.x() - self._last_mouse_pos.x()
        mdy = mouse_pos.y() - self._last_mouse_pos.y()
        self._last_mouse_pos = mouse_pos
        if abs(mdx) < 0.5 and abs(mdy) < 0.5:
            return
        right, up, scale = self._get_cam_vectors()
        if self._drag_axis >= 0:
            axis_3d = self._GIZMO_AXES[self._drag_axis]
            scr_ax = np.dot(axis_3d, right)
            scr_ay = -np.dot(axis_3d, up)
            scr_len = math.hypot(scr_ax, scr_ay)
            if scr_len < 1e-4:
                return
            proj = (mdx * scr_ax + mdy * scr_ay) / scr_len
            self._ik_target = self._ik_target + axis_3d * proj * scale
        else:
            self._ik_target = (
                self._ik_target
                + right * mdx * scale
                + up * (-mdy) * scale
            )
        if self.drag_mode == "goal":
            self._solve_ik_goal(self._ik_target)
        else:
            self._solve_ik(self._ik_target)

    def _solve_ik(self, target_pos, max_iter=15, tol=3e-4) -> None:
        if self.core is None:
            return
        model = self.core.model
        data = self.core.data
        site_id = self._get_ee_site_id()
        if site_id < 0:
            return
        off = self.core.qpos_offset
        n = self.core.num_joints
        vel_off = self.core.qvel_offset
        for _ in range(max_iter):
            mujoco.mj_forward(model, data)
            err = target_pos - data.site_xpos[site_id]
            err_norm = np.linalg.norm(err)
            if err_norm < tol:
                break
            if err_norm > 0.05:
                err = err * (0.05 / err_norm)
            jacp = np.zeros((3, model.nv))
            mujoco.mj_jacSite(model, data, jacp, None, site_id)
            J = jacp[:, vel_off:vel_off + n]
            lam = 0.01 + 0.1 * min(err_norm, 0.2)
            dq = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(3), err)
            dq_norm = np.linalg.norm(dq)
            if dq_norm > 0.15:
                dq *= 0.15 / dq_norm
            for i in range(n):
                lo, hi = self.core.joint_limits[i]
                data.qpos[off + i] = float(
                    np.clip(data.qpos[off + i] + dq[i], lo, hi))
        mujoco.mj_forward(model, data)
        self.core.control_state.manual_targets = data.qpos[off:off + n].copy()

    def _solve_ik_goal(self, target_pos, max_iter=15, tol=3e-4) -> None:
        """在虚拟机器人上求解 IK（不影响真实机器人）。"""
        if self.core is None or self._goal_drag_data is None:
            return
        model = self.core.model
        data = self._goal_drag_data
        site_id = self._get_ee_site_id()
        if site_id < 0:
            return
        off = self.core.qpos_offset
        n = self.core.num_joints
        vel_off = self.core.qvel_offset
        for _ in range(max_iter):
            mujoco.mj_forward(model, data)
            err = target_pos - data.site_xpos[site_id]
            err_norm = np.linalg.norm(err)
            if err_norm < tol:
                break
            if err_norm > 0.05:
                err = err * (0.05 / err_norm)
            jacp = np.zeros((3, model.nv))
            mujoco.mj_jacSite(model, data, jacp, None, site_id)
            J = jacp[:, vel_off:vel_off + n]
            lam = 0.01 + 0.1 * min(err_norm, 0.2)
            dq = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(3), err)
            dq_norm = np.linalg.norm(dq)
            if dq_norm > 0.15:
                dq *= 0.15 / dq_norm
            for i in range(n):
                lo, hi = self.core.joint_limits[i]
                data.qpos[off + i] = float(
                    np.clip(data.qpos[off + i] + dq[i], lo, hi))
        mujoco.mj_forward(model, data)
        self.goal_ghost_config = data.qpos[off:off + n].copy()

    # ==================================================================
    #  鼠标 3D 坐标
    # ==================================================================

    def _get_mouse_3d_pos(self, mouse_pos):
        if self.core is None or self.scene is None:
            return None
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return None
        relx = mouse_pos.x() / w
        rely = 1.0 - mouse_pos.y() / h
        aspect = w / h
        selpnt = np.zeros(3)
        geomid = np.array([-1], dtype=np.int32)
        flexid = np.array([-1], dtype=np.int32)
        skinid = np.array([-1], dtype=np.int32)
        body_id = mujoco.mjv_select(
            self.core.model, self.core.data, self.opt,
            aspect, relx, rely,
            self.scene, selpnt, geomid, flexid, skinid)
        if body_id >= 0:
            return selpnt.copy()
        az = np.radians(self.camera.azimuth)
        el = np.radians(self.camera.elevation)
        cam_pos = np.array(self.camera.lookat) + self.camera.distance * np.array([
            np.cos(el) * np.cos(az),
            np.cos(el) * np.sin(az),
            np.sin(el)])
        fwd = np.array(self.camera.lookat) - cam_pos
        fn = np.linalg.norm(fwd)
        if fn < 1e-10:
            return None
        fwd /= fn
        world_up = np.array([0.0, 0.0, 1.0])
        right = np.cross(fwd, world_up)
        rn = np.linalg.norm(right)
        if rn < 1e-6:
            return None
        right /= rn
        up = np.cross(right, fwd)
        fovy = self.core.model.vis.global_.fovy
        tan_fov = np.tan(np.radians(fovy / 2))
        ndc_x = 2.0 * relx - 1.0
        ndc_y = 2.0 * rely - 1.0
        ray_dir = fwd + right * ndc_x * tan_fov * aspect + up * ndc_y * tan_fov
        ray_dir /= np.linalg.norm(ray_dir)
        if abs(ray_dir[2]) < 1e-10:
            return None
        t = -cam_pos[2] / ray_dir[2]
        if t < 0:
            return None
        return cam_pos + t * ray_dir

    # ==================================================================
    #  拖拽高亮 + 叠加显示
    # ==================================================================

    def _draw_drag_highlight(self) -> None:
        if (self.drag_mode is None or self._ik_target is None
                or self.core is None or self.scene is None):
            return
        if self.scene.ngeom + 2 >= self.scene.maxgeom:
            return
        mujoco.mjv_initGeom(
            self.scene.geoms[self.scene.ngeom],
            mujoco.mjtGeom.mjGEOM_SPHERE,
            np.array([0.016, 0, 0]),
            np.asarray(self._ik_target, dtype=np.float64),
            np.eye(3).flatten(),
            np.array([1.0, 0.7, 0.15, 0.6], dtype=np.float32))
        self.scene.ngeom += 1

    def _draw_overlays(self, width: int, height: int) -> None:
        if self.context is None:
            return
        rect = mujoco.MjrRect(0, 0, width, height)
        if self.mouse_3d_pos is not None:
            p = self.mouse_3d_pos
            mujoco.mjr_overlay(
                mujoco.mjtFontScale.mjFONTSCALE_150,
                mujoco.mjtGridPos.mjGRID_BOTTOMLEFT,
                rect,
                f"XYZ: ({p[0]:+.3f}, {p[1]:+.3f}, {p[2]:+.3f})",
                "", self.context)
        if self.drag_mode is not None:
            if self.drag_mode == "start":
                mode_text = "起点·真实机器人"
            else:
                mode_text = "终点·虚拟机器人"
            ax_name = (self._GIZMO_NAMES[self._drag_axis]
                       if self._drag_axis >= 0 else "Free")
            if self._ik_target is not None:
                t = self._ik_target
                hint = (f"[{mode_text}]  Axis: {ax_name}  "
                        f"TCP: ({t[0]:+.3f}, {t[1]:+.3f}, {t[2]:+.3f})"
                        f"  |  右键旋转")
            else:
                target = "真实机器人" if self.drag_mode == "start" else "橙色虚拟机器人"
                hint = (f"[{mode_text}]  拖拽{target}  "
                        f"点击箭头轴约束  |  右键旋转")
            mujoco.mjr_overlay(
                mujoco.mjtFontScale.mjFONTSCALE_150,
                mujoco.mjtGridPos.mjGRID_TOP,
                rect, hint, "", self.context)


class MainWindow(QMainWindow):
    """主窗口"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MuJoCo 仿真 - 路径规划与碰撞检测")
        self.setMinimumSize(1200, 800)
        
        # 资源路径
        self.asset_root = Path(__file__).parent / "assets"
        
        # 障碍物管理弹窗（懒创建）
        self._obstacle_dialog: ObstacleManagerDialog | None = None

        # 碰撞管理器与规划器（模型加载后初始化）
        self.collision_manager: CollisionManager | None = None
        self.planning_worker: PlanningWorker | None = None
        self.planned_path: list | None = None
        self.plan_start: np.ndarray | None = None
        self.plan_goal: np.ndarray | None = None
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 左侧：MuJoCo 渲染窗口
        self.gl_widget = MuJoCoGLWidget()
        main_layout.addWidget(self.gl_widget, stretch=1)
        
        # 右侧：控制面板
        self.control_panel = self.create_control_panel()
        main_layout.addWidget(self.control_panel)

        self._setup_menu_bar()

        # 初始化仿真
        self.current_model_key = DEFAULT_SIM_MODEL_KEY
        self.load_model(self.current_model_key)
        
        # 主窗口转发键盘到仿真控件，这样点击右侧面板后按键仍能控制仿真
        self.gl_widget.setFocusPolicy(Qt.StrongFocus)
        
        # 设置样式
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a1f;
            }
            QMenuBar {
                background-color: #25252b;
                color: #e8e8e8;
                border-bottom: 1px solid #3a3a45;
                padding: 2px 4px;
            }
            QMenuBar::item {
                padding: 6px 12px;
                background: transparent;
            }
            QMenuBar::item:selected {
                background-color: #3a3a45;
            }
            QMenu {
                background-color: #2a2a32;
                color: #e8e8e8;
                border: 1px solid #3a3a45;
            }
            QMenu::item:selected {
                background-color: #4a9eff;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background: #3a3a45;
            }
            QGroupBox {
                background-color: #25252b;
                border: 1px solid #3a3a45;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 10px;
                color: #ffffff;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QPushButton {
                background-color: #3a3a45;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #4a4a55;
            }
            QPushButton:checked {
                background-color: #4a9eff;
            }
            QPushButton:pressed {
                background-color: #3a8eef;
            }
            QSlider::groove:horizontal {
                height: 8px;
                background: #3a3a45;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #4a9eff;
                width: 18px;
                margin: -5px 0;
                border-radius: 9px;
            }
            QLabel {
                color: #e0e0e0;
                font-size: 12px;
            }
            QFrame#controlPanel {
                background-color: #1e1e24;
                border-left: 1px solid #3a3a45;
                min-width: 320px;
                max-width: 320px;
            }
            /* 滚动区勿用透明：Windows Fusion 下视口常为白底，导致白字/浅色字看不见 */
            QFrame#controlPanel QScrollArea {
                background-color: #1e1e24;
                border: none;
            }
            QFrame#controlPanel QScrollArea > QWidget > QWidget {
                background-color: #1e1e24;
            }
            QFrame#controlPanel QWidget#controlPanelScrollContent {
                background-color: #1e1e24;
            }
            QFrame#controlPanel QGroupBox::title {
                color: #f0f0f0;
            }
            QScrollBar:vertical {
                background: #1e1e24;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: #4a4a55;
                border-radius: 4px;
                min-height: 30px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QDoubleSpinBox {
                background-color: #2a2a32;
                color: #ddd;
                border: 1px solid #3a3a45;
                border-radius: 4px;
                padding: 2px 4px;
                font-size: 12px;
            }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 16px;
                background: #3a3a45;
                border-radius: 2px;
            }
            QComboBox {
                background-color: #2a2a32;
                color: #ddd;
                border: 1px solid #3a3a45;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QComboBox::drop-down {
                background: #3a3a45;
                border-radius: 2px;
                width: 20px;
            }
            QComboBox QAbstractItemView {
                background-color: #2a2a32;
                color: #ddd;
                selection-background-color: #4a9eff;
            }
            QListWidget {
                background-color: #2a2a32;
                color: #ccc;
                border: 1px solid #3a3a45;
                border-radius: 4px;
                font-size: 11px;
            }
            QListWidget::item:selected {
                background-color: #4a9eff;
            }
        """)
        
    def showEvent(self, event):
        """窗口显示后把焦点给仿真区，便于直接按键控制。"""
        super().showEvent(event)
        # 防止窗口被创建在屏幕外（多显示器/分辨率变化常见）
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = geo.x() + max(0, (geo.width() - self.width()) // 2)
            y = geo.y() + max(0, (geo.height() - self.height()) // 2)
            self.move(x, y)
        if self.isMinimized():
            self.showNormal()
        self.gl_widget.setFocus()
        
    def keyPressEvent(self, event):
        """主窗口收到按键时转发给仿真控件，这样无论焦点在左侧还是右侧，按键都能控制仿真。"""
        if self.gl_widget.handle_key(event.key()):
            event.accept()
        else:
            super().keyPressEvent(event)
        
    def _make_spinbox(self, lo: float, hi: float, val: float, step: float = 0.05) -> QDoubleSpinBox:
        sb = QDoubleSpinBox()
        sb.setRange(lo, hi)
        sb.setValue(val)
        sb.setSingleStep(step)
        sb.setDecimals(3)
        sb.setFocusPolicy(Qt.ClickFocus)
        sb.setFixedHeight(28)
        return sb

    def _rad_to_joint_slider(self, rad: float, lo: float, hi: float) -> int:
        if hi <= lo + 1e-9:
            return self._joint_slider_resolution // 2
        t = (float(rad) - lo) / (hi - lo)
        t = max(0.0, min(1.0, t))
        return int(t * self._joint_slider_resolution + 0.5)

    def _joint_slider_to_rad(self, val: int, lo: float, hi: float) -> float:
        return lo + (float(val) / self._joint_slider_resolution) * (hi - lo)

    def _on_joint_slider_pressed(self, joint_idx: int) -> None:
        if 0 <= joint_idx < len(self._joint_slider_dragging):
            self._joint_slider_dragging[joint_idx] = True

    def _on_joint_slider_released(self, joint_idx: int) -> None:
        if 0 <= joint_idx < len(self._joint_slider_dragging):
            self._joint_slider_dragging[joint_idx] = False

    def _on_joint_slider_changed(self, joint_idx: int, value: int) -> None:
        core = self.gl_widget.core
        if core is None or not self._is_arm_model(self.current_model_key):
            return
        if joint_idx >= core.num_joints:
            return
        lo, hi = float(core.joint_limits[joint_idx, 0]), float(core.joint_limits[joint_idx, 1])
        rad = self._joint_slider_to_rad(value, lo, hi)
        off = core.qpos_offset
        core.control_state.manual_targets[joint_idx] = rad
        core.data.qpos[off + joint_idx] = rad
        if core.active_name != "manual":
            core.set_scenario("manual")
            act = self._scene_actions.get("manual")
            if act is not None:
                act.blockSignals(True)
                act.setChecked(True)
                act.blockSignals(False)
        mujoco.mj_forward(core.model, core.data)
        if joint_idx < len(self.joint_value_labels):
            self.joint_value_labels[joint_idx].setText(f"{rad:+.3f} rad")
        self.gl_widget.update()

    def _configure_joint_control_sliders(self) -> None:
        """加载模型后按限位初始化滑块范围与显示。"""
        core = self.gl_widget.core
        if core is None or not self._is_arm_model(self.current_model_key):
            return
        n = min(core.num_joints, len(self.joint_sliders))
        for i in range(len(self.joint_row_widgets)):
            self.joint_row_widgets[i].setVisible(i < n)
        for i in range(n):
            lo, hi = float(core.joint_limits[i, 0]), float(core.joint_limits[i, 1])
            q = float(core.data.qpos[core.qpos_offset + i])
            self.joint_sliders[i].blockSignals(True)
            self.joint_sliders[i].setValue(self._rad_to_joint_slider(q, lo, hi))
            self.joint_sliders[i].blockSignals(False)
            self.joint_value_labels[i].setText(f"{q:+.3f} rad")

    def _sync_joint_sliders_from_core(self) -> None:
        """仿真改变关节角时同步滑块（用户未拖拽该轴时）。"""
        if not self.joint_control_group.isVisible():
            return
        core = self.gl_widget.core
        if core is None:
            return
        n = min(core.num_joints, len(self.joint_sliders))
        for i in range(n):
            if self._joint_slider_dragging[i]:
                continue
            lo, hi = float(core.joint_limits[i, 0]), float(core.joint_limits[i, 1])
            q = float(core.data.qpos[core.qpos_offset + i])
            v = self._rad_to_joint_slider(q, lo, hi)
            if self.joint_sliders[i].value() != v:
                self.joint_sliders[i].blockSignals(True)
                self.joint_sliders[i].setValue(v)
                self.joint_sliders[i].blockSignals(False)
            self.joint_value_labels[i].setText(f"{q:+.3f} rad")

    def _setup_menu_bar(self) -> None:
        menubar = self.menuBar()
        self._model_actions = {}
        ag_model = QActionGroup(self)
        ag_model.setExclusive(True)
        menu_model = menubar.addMenu("机械臂 / 模型")
        for key, cfg in AVAILABLE_MODELS.items():
            act = QAction(cfg["name"], self)
            act.setCheckable(True)
            ag_model.addAction(act)
            menu_model.addAction(act)
            act.triggered.connect(
                lambda _checked, k=key: self._on_model_menu(k))
            self._model_actions[key] = act

        self._scene_actions = {}
        ag_scene = QActionGroup(self)
        ag_scene.setExclusive(True)
        menu_scene = menubar.addMenu("演示")
        scenes = [
            ("manual", "手动控制"),
            ("trajectory", "轨迹演示"),
            ("pick", "抓取放置"),
        ]
        for key, name in scenes:
            act = QAction(name, self)
            act.setCheckable(True)
            ag_scene.addAction(act)
            menu_scene.addAction(act)
            act.triggered.connect(
                lambda _checked, k=key: self._on_scene_menu(k))
            self._scene_actions[key] = act

        menu_tools = menubar.addMenu("工具")
        self._act_obstacle_manager = QAction("障碍物管理…", self)
        self._act_obstacle_manager.setStatusTip("打开障碍物添加/删除窗口（仅机械臂模型）")
        self._act_obstacle_manager.triggered.connect(self._show_obstacle_manager)
        menu_tools.addAction(self._act_obstacle_manager)

        menu_help = menubar.addMenu("帮助")
        act_help = QAction("操作说明", self)
        act_help.setShortcut(QKeySequence("Ctrl+H"))
        act_help.setStatusTip("查看仿真与路径规划操作说明")
        act_help.triggered.connect(self._show_operation_help)
        menu_help.addAction(act_help)

    def _show_operation_help(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("操作说明")
        box.setIcon(QMessageBox.Icon.Information)
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(_OPERATION_HELP_TEXT)
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.exec()

    def _ensure_obstacle_dialog(self) -> ObstacleManagerDialog:
        if self._obstacle_dialog is None:
            self._obstacle_dialog = ObstacleManagerDialog(self)
        return self._obstacle_dialog

    def _show_obstacle_manager(self) -> None:
        if not self._is_arm_model(self.current_model_key):
            QMessageBox.information(
                self, "提示", "障碍物管理仅适用于机械臂模型，请在「机械臂 / 模型」中切换。")
            return
        dlg = self._ensure_obstacle_dialog()
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _sync_drag_buttons_unchecked(self) -> None:
        if self.drag_start_btn is None:
            return
        self.drag_start_btn.setChecked(False)
        self.drag_goal_btn.setChecked(False)
        self.drag_start_btn.setText("拖拽设起点")
        self.drag_goal_btn.setText("拖拽设终点")
        self.drag_hint.setVisible(False)
        if self.gl_widget.core is not None:
            self.pause_btn.setChecked(self.gl_widget.core.control_state.paused)
            self.pause_btn.setText(
                "继续" if self.gl_widget.core.control_state.paused else "暂停")

    def _populate_path_planning_controls(self, outer: QVBoxLayout) -> None:
        """路径规划控件（右侧控制面板）。"""
        gb = QGroupBox("路径规划 (RRT-Connect)")
        plan_layout = QVBoxLayout()
        quick_row = QHBoxLayout()
        set_start_btn = QPushButton("当前位设起点")
        set_start_btn.setFocusPolicy(Qt.NoFocus)
        set_start_btn.clicked.connect(self._on_set_start)
        quick_row.addWidget(set_start_btn)
        set_goal_btn = QPushButton("当前位设终点")
        set_goal_btn.setFocusPolicy(Qt.NoFocus)
        set_goal_btn.clicked.connect(self._on_set_goal)
        quick_row.addWidget(set_goal_btn)
        plan_layout.addLayout(quick_row)

        drag_row = QHBoxLayout()
        self.drag_start_btn = QPushButton("拖拽设起点")
        self.drag_start_btn.setCheckable(True)
        self.drag_start_btn.setFocusPolicy(Qt.NoFocus)
        self.drag_start_btn.setStyleSheet(
            "QPushButton { background-color: #2d5a3d; }"
            "QPushButton:hover { background-color: #3a7050; }"
            "QPushButton:checked { background-color: #e08030; color: #000; }"
        )
        self.drag_start_btn.clicked.connect(self._on_drag_start_toggled)
        drag_row.addWidget(self.drag_start_btn)
        self.drag_goal_btn = QPushButton("拖拽设终点")
        self.drag_goal_btn.setCheckable(True)
        self.drag_goal_btn.setFocusPolicy(Qt.NoFocus)
        self.drag_goal_btn.setStyleSheet(
            "QPushButton { background-color: #3a4a6e; }"
            "QPushButton:hover { background-color: #4a5e8a; }"
            "QPushButton:checked { background-color: #e08030; color: #000; }"
        )
        self.drag_goal_btn.clicked.connect(self._on_drag_goal_toggled)
        drag_row.addWidget(self.drag_goal_btn)
        plan_layout.addLayout(drag_row)

        self.drag_hint = QLabel("")
        self.drag_hint.setWordWrap(True)
        self.drag_hint.setStyleSheet("color: #fa0; font-size: 10px;")
        self.drag_hint.setVisible(False)
        plan_layout.addWidget(self.drag_hint)

        self.start_label = QLabel("起点: 未设定")
        self.start_label.setWordWrap(True)
        self.start_label.setStyleSheet("color: #8f8; font-size: 11px;")
        plan_layout.addWidget(self.start_label)
        self.goal_label = QLabel("终点: 未设定")
        self.goal_label.setWordWrap(True)
        self.goal_label.setStyleSheet("color: #f88; font-size: 11px;")
        plan_layout.addWidget(self.goal_label)

        param_row = QHBoxLayout()
        param_row.addWidget(QLabel("最大迭代:"))
        self.max_iter_spin = self._make_spinbox(500, 50000, 5000, 500)
        self.max_iter_spin.setDecimals(0)
        param_row.addWidget(self.max_iter_spin)
        plan_layout.addLayout(param_row)

        step_row = QHBoxLayout()
        step_row.addWidget(QLabel("步长(rad):"))
        self.step_size_spin = self._make_spinbox(0.02, 1.0, 0.15, 0.01)
        step_row.addWidget(self.step_size_spin)
        plan_layout.addLayout(step_row)

        plan_row = QHBoxLayout()
        self.plan_btn = QPushButton("开始规划")
        self.plan_btn.setFocusPolicy(Qt.NoFocus)
        self.plan_btn.setStyleSheet(
            "QPushButton { background-color: #2a6e3f; } "
            "QPushButton:hover { background-color: #358750; }")
        self.plan_btn.clicked.connect(self._on_plan)
        plan_row.addWidget(self.plan_btn)
        self.exec_btn = QPushButton("执行路径")
        self.exec_btn.setFocusPolicy(Qt.NoFocus)
        self.exec_btn.setEnabled(False)
        self.exec_btn.setStyleSheet(
            "QPushButton { background-color: #2a4e8f; } "
            "QPushButton:hover { background-color: #3565a8; } "
            "QPushButton:disabled { background-color: #333; color: #666; }")
        self.exec_btn.clicked.connect(self._on_execute_path)
        plan_row.addWidget(self.exec_btn)
        plan_layout.addLayout(plan_row)

        self.plan_status = QLabel("就绪")
        self.plan_status.setWordWrap(True)
        self.plan_status.setStyleSheet("color: #aaa; font-size: 11px;")
        plan_layout.addWidget(self.plan_status)

        gb.setLayout(plan_layout)
        self.path_planning_group = gb
        outer.addWidget(gb)

    def _on_model_menu(self, key: str) -> None:
        if key != self.current_model_key:
            self.load_model(key)
        else:
            act = self._model_actions.get(key)
            if act is not None:
                act.setChecked(True)

    def _on_scene_menu(self, key: str) -> None:
        if self.gl_widget.core:
            self.gl_widget.core.set_scenario(key)
        act = self._scene_actions.get(key)
        if act is not None:
            act.setChecked(True)
        self.gl_widget.update()

    def create_control_panel(self):
        """创建控制面板（可滚动）"""
        panel = QFrame()
        panel.setObjectName("controlPanel")

        scroll = QScrollArea()
        scroll.setObjectName("controlPanelScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setAttribute(Qt.WA_StyledBackground, True)

        content = QWidget()
        content.setObjectName("controlPanelScrollContent")
        content.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # ── 标题 ──
        title_label = QLabel("交互控制面板")
        title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        layout.addWidget(title_label)
        hint = QLabel(
            "菜单：机械臂/模型、演示、工具→障碍物、帮助 · 左侧仿真 · 右侧路径规划（机械臂） · "
            "键盘 1–6 关节 · Space 暂停 · R 重置"
        )
        hint.setStyleSheet("color: #888; font-size: 11px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # ── 机械臂各轴滑块控制 ──
        self._joint_slider_resolution = 10000
        self._joint_slider_dragging: list[bool] = [False] * 7
        self.joint_control_group = QGroupBox("各轴控制（机械臂）")
        jc_layout = QVBoxLayout()
        self.joint_sliders: List[QSlider] = []
        self.joint_value_labels: List[QLabel] = []
        self.joint_row_widgets: List[QWidget] = []
        for ji in range(7):
            row_w = QWidget()
            row = QHBoxLayout(row_w)
            row.setContentsMargins(0, 2, 0, 2)
            row.addWidget(QLabel(f"J{ji + 1}"))
            sl = QSlider(Qt.Horizontal)
            sl.setFocusPolicy(Qt.NoFocus)
            sl.setRange(0, self._joint_slider_resolution)
            sl.setFixedHeight(22)
            sl.valueChanged.connect(partial(self._on_joint_slider_changed, ji))
            sl.sliderPressed.connect(partial(self._on_joint_slider_pressed, ji))
            sl.sliderReleased.connect(partial(self._on_joint_slider_released, ji))
            row.addWidget(sl, stretch=1)
            vl = QLabel("+0.000 rad")
            vl.setMinimumWidth(88)
            vl.setStyleSheet("color: #9cf; font-size: 11px;")
            vl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row.addWidget(vl)
            jc_layout.addWidget(row_w)
            self.joint_sliders.append(sl)
            self.joint_value_labels.append(vl)
            self.joint_row_widgets.append(row_w)
        self.joint_control_group.setLayout(jc_layout)
        self.joint_control_group.setVisible(False)
        layout.addWidget(self.joint_control_group)

        self._populate_path_planning_controls(layout)
        self.path_planning_group.setVisible(False)

        # ══════════════════════════════════════════
        # ── 碰撞检测状态 ──
        # ══════════════════════════════════════════
        self.collision_group = QGroupBox("碰撞检测")
        coll_layout = QVBoxLayout()

        self.collision_indicator = QLabel("● 无碰撞")
        self.collision_indicator.setStyleSheet("color: #4f4; font-size: 13px; font-weight: bold;")
        coll_layout.addWidget(self.collision_indicator)

        self.contact_label = QLabel("接触点: 0")
        self.contact_label.setStyleSheet("color: #aaa; font-size: 11px;")
        coll_layout.addWidget(self.contact_label)

        self.collision_detail = QLabel("")
        self.collision_detail.setWordWrap(True)
        self.collision_detail.setStyleSheet("color: #888; font-size: 10px;")
        self.collision_detail.setMaximumHeight(50)
        coll_layout.addWidget(self.collision_detail)

        self.collision_group.setLayout(coll_layout)
        layout.addWidget(self.collision_group)

        # ── 速度控制 ──
        speed_group = QGroupBox("速度")
        speed_layout = QVBoxLayout()
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setFocusPolicy(Qt.NoFocus)
        self.speed_slider.setRange(30, 270)
        self.speed_slider.setValue(100)
        self.speed_slider.valueChanged.connect(self.on_speed_changed)
        speed_layout.addWidget(self.speed_slider)
        self.speed_label = QLabel("倍率: 1.00x")
        speed_layout.addWidget(self.speed_label)
        speed_group.setLayout(speed_layout)
        layout.addWidget(speed_group)

        # ── 步态幅度（四足）──
        gait_group = QGroupBox("步态幅度（四足）")
        gait_layout = QVBoxLayout()
        self.gait_slider = QSlider(Qt.Horizontal)
        self.gait_slider.setFocusPolicy(Qt.NoFocus)
        self.gait_slider.setRange(10, 200)
        self.gait_slider.setValue(100)
        self.gait_slider.valueChanged.connect(self.on_gait_changed)
        gait_layout.addWidget(self.gait_slider)
        self.gait_label = QLabel("幅度: 1.00x")
        gait_layout.addWidget(self.gait_label)
        gait_group.setLayout(gait_layout)
        layout.addWidget(gait_group)
        self.gait_slider.setEnabled(False)

        # ── 关节状态 ──
        status_group = QGroupBox("关节状态")
        status_layout = QVBoxLayout()
        self.status_labels = []
        for i in range(6):
            label = QLabel(f"J{i+1}: --")
            status_layout.addWidget(label)
            self.status_labels.append(label)
        status_group.setLayout(status_layout)
        layout.addWidget(status_group)

        # ── 控制按钮 ──
        btn_layout = QHBoxLayout()
        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setCheckable(True)
        self.pause_btn.setFocusPolicy(Qt.NoFocus)
        self.pause_btn.clicked.connect(self.on_pause_clicked)
        btn_layout.addWidget(self.pause_btn)
        reset_btn = QPushButton("重置")
        reset_btn.setFocusPolicy(Qt.NoFocus)
        reset_btn.clicked.connect(self.on_reset_clicked)
        btn_layout.addWidget(reset_btn)
        layout.addLayout(btn_layout)

        layout.addStretch()

        scroll.setWidget(content)
        vp = scroll.viewport()
        vp.setAutoFillBackground(True)
        vpal = vp.palette()
        vpal.setColor(QPalette.ColorRole.Window, QColor("#1e1e24"))
        vp.setPalette(vpal)

        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.addWidget(scroll)

        # 状态更新定时器
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.update_status)
        self.status_timer.start(50)

        # 添加自动演示控制面板
        self.demo_controller = DemoController(self)
        demo_panel = self.demo_controller.create_control_panel()
        layout.addWidget(demo_panel)

        return panel
        
    def _is_arm_model(self, model_key: str) -> bool:
        config = AVAILABLE_MODELS.get(model_key, {})
        return config.get("qpos_offset", 0) == 0 and config.get("joints", 0) <= 7

    def load_model(self, model_key):
        """加载模型"""
        print(f"Loading model: {model_key}")
        model_config = AVAILABLE_MODELS[model_key]
        asset_path = self.asset_root / model_config["xml_file"]
        
        if not asset_path.exists():
            QMessageBox.critical(self, "Error", f"Model file not found: {asset_path}")
            return

        xml_path = resolve_model_xml_with_scene_floor(asset_path, model_key)
        if xml_path != asset_path:
            print(f"Using scene floor patch: {xml_path}")
        xml_path = resolve_model_xml_with_tool_tcp(xml_path, model_key)

        try:
            if self.gl_widget.core is None:
                print("Initializing simulation...")
                self.gl_widget.initialize_simulation(xml_path, model_config, model_key)
            else:
                print("Switching model...")
                self.gl_widget.switch_model(xml_path, model_config, model_key)
                
            self.current_model_key = model_key
            os.environ["QIYU_SIM_MODEL_KEY"] = model_key
            print(f"Model loaded successfully: {model_key}")
            
            # 初始化碰撞管理器（机械臂模型；与仿真共用带地板的 XML）
            is_arm = self._is_arm_model(model_key)
            if is_arm:
                self.collision_manager = CollisionManager(xml_path, model_config)
            else:
                self.collision_manager = None

            # 根据模型类型显示/隐藏相应控件
            self._act_obstacle_manager.setEnabled(is_arm)
            self.collision_group.setVisible(is_arm)
            self.joint_control_group.setVisible(is_arm)
            self.path_planning_group.setVisible(is_arm)
            if not is_arm and self._obstacle_dialog is not None:
                self._obstacle_dialog.hide()
            if is_arm:
                self._configure_joint_control_sliders()

            if self.gl_widget.drag_mode is not None:
                self._exit_drag_mode()

            # 重置规划状态 + Ghost
            self.planned_path = None
            self.plan_start = None
            self.plan_goal = None
            self.gl_widget.path_markers.clear()
            self.gl_widget.start_ghost_config = None
            self.gl_widget.goal_ghost_config = None
            self.gl_widget.mouse_3d_pos = None
            self.exec_btn.setEnabled(False)
            self.plan_status.setText("就绪")
            self.start_label.setText("起点: 未设定")
            self.goal_label.setText("终点: 未设定")
            if self._obstacle_dialog is not None:
                self._obstacle_dialog.obstacle_list.clear()

            # 菜单：同步当前模型与默认「手动控制」场景
            for k, act in self._model_actions.items():
                act.blockSignals(True)
                act.setChecked(k == model_key)
                act.blockSignals(False)
            if "manual" in self._scene_actions:
                for k, act in self._scene_actions.items():
                    act.blockSignals(True)
                    act.setChecked(k == "manual")
                    act.blockSignals(False)
            if self.gl_widget.core:
                self.gl_widget.core.set_scenario("manual")
                gait_scale = float(getattr(self.gl_widget.core, "gait_scale", 1.0))
                self.gait_slider.setValue(int(max(10, min(200, round(gait_scale * 100)))))
                enabled = getattr(self.gl_widget.core, "num_joints", 0) == 12
                self.gait_slider.setEnabled(enabled)
                self.gait_label.setText(f"幅度: {gait_scale:.2f}x" if enabled else "幅度: -")
        except Exception as e:
            print(f"Error loading model: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load model: {e}")
        
    def on_speed_changed(self, value):
        """速度改变回调"""
        speed = value / 100.0
        self.speed_label.setText(f"倍率: {speed:.2f}x")
        if self.gl_widget.core:
            self.gl_widget.core.control_state.speed_scale = speed

    def on_gait_changed(self, value):
        """步态幅度改变回调（四足）"""
        scale = value / 100.0
        self.gait_label.setText(f"幅度: {scale:.2f}x")
        if self.gl_widget.core:
            self.gl_widget.core.control_state.gait_scale = scale
            self.gl_widget.update()
            
    def on_pause_clicked(self):
        """暂停按钮回调"""
        if self.gl_widget.core:
            self.gl_widget.core.control_state.paused = self.pause_btn.isChecked()
            self.pause_btn.setText("继续" if self.pause_btn.isChecked() else "暂停")
            self.gl_widget.update()
            
    def on_reset_clicked(self):
        """重置按钮回调"""
        if self.gl_widget.core:
            self.gl_widget.core.reset()
            self.pause_btn.setChecked(False)
            self.pause_btn.setText("暂停")
            self.gl_widget.update()
            
    # ------------------------------------------------------------------
    # 障碍物管理
    # ------------------------------------------------------------------

    def _on_add_obstacle(self):
        if self.collision_manager is None or self._obstacle_dialog is None:
            return
        d = self._obstacle_dialog
        pos = [d.obs_px.value(), d.obs_py.value(), d.obs_pz.value()]
        shape = d.obs_shape_combo.currentText()
        if shape == "sphere":
            size = [d.obs_sx.value()]
        elif shape == "cylinder":
            size = [d.obs_sx.value(), d.obs_sz.value()]
        else:
            size = [d.obs_sx.value(), d.obs_sy.value(), d.obs_sz.value()]
        obs = self.collision_manager.add_obstacle(pos, size, shape)
        d.obstacle_list.addItem(
            f"{obs.name} [{shape}] ({pos[0]:.2f},{pos[1]:.2f},{pos[2]:.2f})")
        self._reload_model_with_obstacles()

    def _on_add_preset_obstacle(self):
        if self.collision_manager is None or self._obstacle_dialog is None:
            return
        d = self._obstacle_dialog
        presets = [
            ([0.4, 0.0, 0.3], [0.05, 0.05, 0.15], "box", "柱体"),
            ([0.3, 0.3, 0.2], [0.06], "sphere", "球体"),
            ([-0.3, 0.2, 0.4], [0.04, 0.04, 0.04], "box", "方块"),
            ([0.0, 0.4, 0.15], [0.03, 0.12], "cylinder", "圆柱"),
        ]
        idx = len(self.collision_manager.obstacles) % len(presets)
        pos, size, shape, label = presets[idx]
        obs = self.collision_manager.add_obstacle(pos, size, shape)
        d.obstacle_list.addItem(
            f"{obs.name} [{label}] ({pos[0]:.2f},{pos[1]:.2f},{pos[2]:.2f})")
        self._reload_model_with_obstacles()

    def _on_remove_obstacle(self):
        if self.collision_manager is None or self._obstacle_dialog is None:
            return
        d = self._obstacle_dialog
        row = d.obstacle_list.currentRow()
        if row >= 0:
            self.collision_manager.remove_obstacle(row)
            d.obstacle_list.takeItem(row)
            self._reload_model_with_obstacles()

    def _on_clear_obstacles(self):
        if self.collision_manager is None or self._obstacle_dialog is None:
            return
        d = self._obstacle_dialog
        self.collision_manager.clear_obstacles()
        d.obstacle_list.clear()
        self._reload_model_with_obstacles()

    def _reload_model_with_obstacles(self):
        """重新加载包含障碍物的模型，保留当前关节状态。"""
        if self.collision_manager is None or self.gl_widget.core is None:
            return
        saved_qpos = self.gl_widget.core.data.qpos.copy()
        saved_scenario = self.gl_widget.core.active_name
        saved_start = self.gl_widget.start_ghost_config
        saved_goal = self.gl_widget.goal_ghost_config

        xml_path = self.collision_manager.build_sim_xml_path()
        model_config = AVAILABLE_MODELS[self.current_model_key]
        self.gl_widget.switch_model(xml_path, model_config, self.current_model_key)

        core = self.gl_widget.core
        n = min(len(saved_qpos), len(core.data.qpos))
        core.data.qpos[:n] = saved_qpos[:n]
        mujoco.mj_forward(core.model, core.data)

        off = core.qpos_offset
        nj = core.num_joints
        core.control_state.manual_targets = core.data.qpos[off:off + nj].copy()
        if saved_scenario in core.scenarios:
            core.set_scenario(saved_scenario)
        self.gl_widget.start_ghost_config = saved_start
        self.gl_widget.goal_ghost_config = saved_goal
        if self._is_arm_model(self.current_model_key):
            self._configure_joint_control_sliders()

    # ------------------------------------------------------------------
    # 路径规划
    # ------------------------------------------------------------------

    def _fmt_angles(self, angles: np.ndarray) -> str:
        return "[" + ", ".join(f"{a:.2f}" for a in angles) + "]"

    def _capture_current_config(self) -> np.ndarray | None:
        if self.gl_widget.core is None:
            return None
        core = self.gl_widget.core
        off = core.qpos_offset
        return core.data.qpos[off:off + core.num_joints].copy()

    def _on_set_start(self):
        cfg = self._capture_current_config()
        if cfg is not None:
            self.plan_start = cfg
            self.start_label.setText(f"起点: {self._fmt_angles(cfg)}")
            self.gl_widget.start_ghost_config = cfg.copy()

    def _on_set_goal(self):
        cfg = self._capture_current_config()
        if cfg is not None:
            self.plan_goal = cfg
            self.goal_label.setText(f"终点: {self._fmt_angles(cfg)}")
            self.gl_widget.goal_ghost_config = cfg.copy()

    def _exit_drag_mode(self):
        """退出拖拽模式的公共清理。"""
        self.gl_widget.set_drag_mode(None)
        self._sync_drag_buttons_unchecked()

    def _on_drag_start_toggled(self):
        if self.drag_start_btn.isChecked():
            self.drag_goal_btn.setChecked(False)
            self.drag_goal_btn.setText("拖拽设终点")
            self.gl_widget.set_drag_mode("start")
            self.drag_start_btn.setText("确认起点 ✓")
            self.drag_hint.setText(
                "拖拽真实机器人设起点 → 点击「确认起点」")
            self.drag_hint.setVisible(True)
        else:
            cfg = self._capture_current_config()
            if cfg is not None:
                self.plan_start = cfg
                self.start_label.setText(f"起点: {self._fmt_angles(cfg)}")
                self.gl_widget.start_ghost_config = cfg.copy()
            self._exit_drag_mode()

    def _on_drag_goal_toggled(self):
        if self.drag_goal_btn.isChecked():
            self.drag_start_btn.setChecked(False)
            self.drag_start_btn.setText("拖拽设起点")
            self.gl_widget.set_drag_mode("goal")
            self.drag_goal_btn.setText("确认终点 ✓")
            self.drag_hint.setText(
                "拖拽橙色虚拟机器人设终点（真实机器人不动）→ 点击「确认终点」")
            self.drag_hint.setVisible(True)
        else:
            cfg = self.gl_widget.goal_ghost_config
            if cfg is None:
                cfg = self._capture_current_config()
            if cfg is not None:
                cfg = cfg.copy()
                self.plan_goal = cfg
                self.goal_label.setText(f"终点: {self._fmt_angles(cfg)}")
                self.gl_widget.goal_ghost_config = cfg.copy()
            self._exit_drag_mode()

    def _on_plan(self):
        if self.collision_manager is None:
            return
        if self.plan_start is None or self.plan_goal is None:
            QMessageBox.warning(self, "提示", "请先设定起点和终点！\n将机械臂调到目标姿态后点击「设为起点/终点」。")
            return
        if self.planning_worker is not None and self.planning_worker.isRunning():
            QMessageBox.information(self, "提示", "规划正在进行中...")
            return

        self.plan_btn.setEnabled(False)
        self.exec_btn.setEnabled(False)
        self.plan_status.setText("正在规划...")
        self.plan_status.setStyleSheet("color: #ff0; font-size: 11px;")
        self.gl_widget.path_markers.clear()

        limits = self.collision_manager.get_joint_limits()
        planner = RRTConnect(
            collision_fn=self.collision_manager.check_collision,
            joint_limits=limits,
            step_size=self.step_size_spin.value(),
            max_iterations=int(self.max_iter_spin.value()),
        )
        self.planning_worker = PlanningWorker(planner, self.plan_start, self.plan_goal)
        self.planning_worker.finished.connect(self._on_plan_finished)
        self.planning_worker.start()

    def _on_plan_finished(self, result: PlanningResult):
        self.plan_btn.setEnabled(True)
        if result.success:
            self.planned_path = result.path
            self.exec_btn.setEnabled(True)
            self.plan_status.setText(result.message)
            self.plan_status.setStyleSheet("color: #4f4; font-size: 11px;")
            self._compute_path_markers(result.path)
            if len(result.path) >= 2:
                self.gl_widget.start_ghost_config = np.array(
                    result.path[0])
                self.gl_widget.goal_ghost_config = np.array(
                    result.path[-1])
        else:
            self.planned_path = None
            self.exec_btn.setEnabled(False)
            self.plan_status.setText(result.message)
            self.plan_status.setStyleSheet("color: #f44; font-size: 11px;")
        self.planning_worker = None

    def _compute_path_markers(self, path: list):
        """计算路径上每个路点的末端执行器位置用于可视化。"""
        if self.collision_manager is None:
            return
        self.gl_widget.path_markers.clear()
        for q in path:
            pos = self.collision_manager.get_ee_position(q)
            if pos is not None:
                self.gl_widget.path_markers.append(pos)

    def _on_execute_path(self):
        if self.planned_path is None or self.gl_widget.core is None:
            return
        core = self.gl_widget.core
        scenario = core.path_scenario
        scenario.set_path(self.planned_path)
        core.set_scenario("path")
        self.plan_status.setText("正在执行路径...")
        self.plan_status.setStyleSheet("color: #8af; font-size: 11px;")
        self.gl_widget.start_ghost_config = None
        self.gl_widget.goal_ghost_config = None

    # ------------------------------------------------------------------
    # 状态更新
    # ------------------------------------------------------------------

    def update_status(self):
        """更新状态显示"""
        if self.gl_widget.core is None:
            return
            
        core = self.gl_widget.core
        num_joints = min(core.num_joints, 6)
        qo, vo = getattr(core, "qpos_offset", 0), getattr(core, "qvel_offset", 0)
        for i in range(num_joints):
            qpos = core.data.qpos[qo + i]
            qvel = core.data.qvel[vo + i]
            self.status_labels[i].setText(
                f"J{i+1}: {qpos:+.2f} rad | {qvel:+.2f} rad/s"
            )

        self._sync_joint_sliders_from_core()

        # 更新暂停按钮状态
        if core.control_state.paused != self.pause_btn.isChecked():
            self.pause_btn.setChecked(core.control_state.paused)
            self.pause_btn.setText("继续" if core.control_state.paused else "暂停")

        # 碰撞检测状态（实时读取仿真中的接触数据）
        if self._is_arm_model(self.current_model_key):
            ncon = core.data.ncon
            if ncon > 0:
                self.collision_indicator.setText(f"● 检测到碰撞!")
                self.collision_indicator.setStyleSheet("color: #f44; font-size: 13px; font-weight: bold;")
                self.contact_label.setText(f"接触点: {ncon}")
                details = []
                for i in range(min(ncon, 3)):
                    c = core.data.contact[i]
                    g1 = mujoco.mj_id2name(core.model, mujoco.mjtObj.mjOBJ_GEOM, c.geom1) or f"geom{c.geom1}"
                    g2 = mujoco.mj_id2name(core.model, mujoco.mjtObj.mjOBJ_GEOM, c.geom2) or f"geom{c.geom2}"
                    details.append(f"{g1} ↔ {g2}")
                self.collision_detail.setText("\n".join(details))
            else:
                self.collision_indicator.setText("● 无碰撞")
                self.collision_indicator.setStyleSheet("color: #4f4; font-size: 13px; font-weight: bold;")
                self.contact_label.setText("接触点: 0")
                self.collision_detail.setText("")

        # 拖拽模式：实时更新 TCP 位姿提示
        gw = self.gl_widget
        if gw.drag_mode is not None:
            is_goal = gw.drag_mode == "goal"
            mode_name = "终点(虚拟)" if is_goal else "起点(真实)"
            ik_t = gw._ik_target
            ax = gw._drag_axis
            ax_name = ["X轴", "Y轴", "Z轴"][ax] if ax >= 0 else "自由"
            if ik_t is not None:
                self.drag_hint.setText(
                    f"设{mode_name} · {ax_name} · TCP: "
                    f"({ik_t[0]:+.3f}, {ik_t[1]:+.3f}, {ik_t[2]:+.3f})")
            else:
                target = "橙色虚拟机器人" if is_goal else "真实机器人"
                self.drag_hint.setText(
                    f"设{mode_name} · 拖拽{target}")

        # 路径执行完成检测
        if (core.active_name == "path"
            and hasattr(core, "path_scenario")
            and core.path_scenario.finished):
            self.plan_status.setText("路径执行完成")
            self.plan_status.setStyleSheet("color: #4f4; font-size: 11px;")


def main():
    """主函数"""
    # 在 Windows 上优先使用 Desktop OpenGL，避免 ANGLE/驱动兼容导致窗口不显示或黑屏
    QApplication.setAttribute(Qt.AA_UseDesktopOpenGL, True)

    fmt = QSurfaceFormat()
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)
    
    # 设置应用样式
    app.setStyle("Fusion")
    
    # 创建并显示主窗口
    window = MainWindow()
    window.show()
    window.raise_()
    window.activateWindow()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
