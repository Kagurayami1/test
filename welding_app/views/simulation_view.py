from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from welding_app.backend.simulation.workpiece_pose_runtime import resolve_model_xml_with_workpiece_pose
from welding_app.backend.simulation.weld_pose import WeldPoseGuide
from welding_app.config import ASSET_ROOT
from welding_app.io.workpiece_pose_result import LoadedWorkpiecePoseResult


class SimulationView(QWidget):
    """主仿真视图；含实机关节同步与仿真关节测试等信号。"""

    logMessage = Signal(str, str)
    modelLoaded = Signal(str)
    realRobotMirrorDisabledForSimTest = Signal()
    realRobotTcpMirrorDisabledForSimTest = Signal()
    simulationPauseStateChanged = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.asset_root = ASSET_ROOT
        self.current_model_key: str | None = None
        self._registered_workpiece_pose: LoadedWorkpiecePoseResult | None = None
        self._mirror_real_robot_desired = False
        self._mirror_tcp_desired = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 启动即嵌入 GL（勿等 load_model 再 addWidget，否则 Windows 会闪出第二个全屏原生窗）
        from welding_app.backend.simulation.robot_demo_pyside6 import MuJoCoGLWidget

        self.gl_widget = MuJoCoGLWidget(self)
        self.gl_widget.setMinimumSize(640, 420)
        layout.addWidget(self.gl_widget)

        self._boot_overlay = QLabel("3D机器人焊接仿真视图", self.gl_widget)
        self._boot_overlay.setObjectName("simulationPlaceholder")
        self._boot_overlay.setStyleSheet(
            "background:#070b10; color:#6f8293; font-size:24px; font-weight:700;"
            "border:1px solid #263746;"
        )
        self._boot_overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._boot_overlay.setMinimumSize(640, 420)
        self._sync_boot_overlay_geometry()

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._sync_boot_overlay_geometry()
        super().resizeEvent(event)

    def _sync_boot_overlay_geometry(self) -> None:
        if hasattr(self, "_boot_overlay") and self._boot_overlay.isVisible():
            self._boot_overlay.setGeometry(self.gl_widget.rect())

    def _ensure_gl_widget(self):
        return self.gl_widget

    def load_model(self, model_key: str) -> bool:
        from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS

        try:
            config = AVAILABLE_MODELS[model_key]
        except KeyError:
            self.logMessage.emit(f"未知机器人模型：{model_key}", "ERROR")
            return False

        model_path = self.asset_root / config["xml_file"]
        try:
            gl_widget = self._ensure_gl_widget()
            xml_path = self._resolve_model_xml(model_path, model_key)
            same_model_reload = (
                gl_widget.core is not None and self.current_model_key == model_key
            )
            if gl_widget.core is None:
                gl_widget.initialize_simulation(xml_path, config, model_key)
            elif same_model_reload:
                gl_widget.reload_model_preserve_pose(xml_path, config, model_key)
            else:
                gl_widget.switch_model(xml_path, config, model_key)
            self.current_model_key = model_key
            self._boot_overlay.hide()
            gl_widget.setFocus()
            gl_widget.set_mirror_real_robot(self._mirror_real_robot_desired)
            self.modelLoaded.emit(model_key)
            if not same_model_reload:
                self.logMessage.emit(f"已加载机器人模型：{model_key}", "INFO")
            return True
        except Exception as exc:
            self.logMessage.emit(f"加载模型失败：{exc}", "ERROR")
            return False

    def _resolve_model_xml(self, model_path: Path, model_key: str) -> Path:
        from welding_app.backend.simulation.scene_floor_runtime import resolve_model_xml_with_scene_floor
        from welding_app.backend.simulation.tool_tcp_xml import resolve_model_xml_with_tool_tcp

        xml_path = resolve_model_xml_with_scene_floor(model_path, model_key)
        if self._registered_workpiece_pose is not None:
            xml_path = resolve_model_xml_with_workpiece_pose(
                xml_path,
                model_key,
                self._registered_workpiece_pose,
            )
        xml_path = resolve_model_xml_with_tool_tcp(xml_path, model_key)
        return xml_path

    def set_registered_workpiece_pose_result(self, pose_result: LoadedWorkpiecePoseResult) -> None:
        self._registered_workpiece_pose = pose_result
        if self.current_model_key is None:
            self.logMessage.emit("配准工件位姿已加载，机器人模型加载后显示。", "INFO")
            return
        if not self.load_model(self.current_model_key):
            return
        self.logMessage.emit(
            f"配准工件已加载：{pose_result.workpiece_name} "
            f"rmse={pose_result.registration.rmse_mm:.3f} mm（已保持当前机器人位姿）",
            "INFO",
        )

    def clear_registered_workpiece_pose_result(self) -> None:
        if self._registered_workpiece_pose is None:
            self.logMessage.emit("当前没有已加载的配准工件。", "INFO")
            return
        self._registered_workpiece_pose = None
        if self.current_model_key is not None:
            self.load_model(self.current_model_key)
        self.logMessage.emit("已清除仿真中的配准工件。", "INFO")

    def set_viewport_rendering_enabled(self, enabled: bool) -> None:
        if self.gl_widget is not None:
            self.gl_widget.set_viewport_rendering_enabled(enabled)

    def reset_simulation(self) -> None:
        if self.gl_widget is None or self.gl_widget.core is None:
            self.logMessage.emit("尚未加载机器人，无法复位", "WARN")
            return
        self.gl_widget.core.reset()
        self.gl_widget.update()
        self.logMessage.emit("仿真已复位", "INFO")

    def set_paused(self, paused: bool, *, log: bool = True) -> None:
        if self.gl_widget is None or self.gl_widget.core is None:
            if log:
                self.logMessage.emit("尚未加载机器人，无法切换暂停状态", "WARN")
            return
        self.gl_widget.core.control_state.paused = paused
        self.gl_widget.update()
        if log:
            self.logMessage.emit("仿真暂停" if paused else "仿真继续", "INFO")

    def set_real_robot_joint_mirror_enabled(self, on: bool, *, log: bool = True) -> None:
        self._mirror_real_robot_desired = bool(on)
        if self.gl_widget is not None:
            self.gl_widget.set_mirror_real_robot(self._mirror_real_robot_desired)
        if log:
            self.logMessage.emit(
                "已开启实机关节同步到仿真。"
                if on
                else "已关闭实机关节同步",
                "INFO",
            )

    def set_real_robot_tcp_mirror_enabled(self, on: bool, *, log: bool = True) -> None:
        self._mirror_tcp_desired = bool(on)
        if log:
            self.logMessage.emit(
                "已开启实机 TCP 位姿同步到仿真。"
                if on
                else "已关闭实机 TCP 同步到仿真",
                "INFO",
            )

    def get_arm_joint_positions_radians(self) -> tuple[float, ...] | None:
        if self.gl_widget is None or self.gl_widget.core is None:
            return None
        core = self.gl_widget.core
        off = int(core.qpos_offset)
        n = int(core.num_joints)
        arr = np.asarray(core.data.qpos[off : off + n], dtype=np.float64)
        return tuple(float(x) for x in arr)

    def current_planned_joint_path(self) -> tuple[tuple[float, ...], ...]:
        if self.gl_widget is None or self.gl_widget.core is None:
            return ()
        scenario = getattr(self.gl_widget.core, "path_scenario", None)
        raw_path = getattr(scenario, "path", None)
        if not raw_path:
            return ()
        result: list[tuple[float, ...]] = []
        for point in raw_path:
            arr = np.asarray(point, dtype=np.float64).ravel()
            if arr.size == 0 or not np.isfinite(arr).all():
                return ()
            result.append(tuple(float(x) for x in arr))
        return tuple(result)

    def apply_real_robot_tcp_pose_mm_rad(
        self,
        x_mm: float,
        y_mm: float,
        z_mm: float,
        rx_rad: float,
        ry_rad: float,
        rz_rad: float,
    ) -> None:
        if not self._mirror_tcp_desired:
            return
        if self.gl_widget is None or self.gl_widget.core is None:
            return
        ok, err = self.gl_widget.apply_real_tcp_pose_mm_rad(
            x_mm, y_mm, z_mm, rx_rad, ry_rad, rz_rad
        )
        self.gl_widget.update()
        if not ok and err:
            self.logMessage.emit(f"实机 TCP→仿真 IK：{err}", "WARN")

    def apply_real_robot_joint_mirror(self, joints_rad: object) -> None:
        if self.gl_widget is None or self.gl_widget.core is None:
            return
        self.gl_widget.apply_mirror_joint_positions(joints_rad)
        self.gl_widget.update()

    def set_camera_point_cloud_overlay(
        self,
        points_m: np.ndarray,
        colors: np.ndarray | None = None,
    ) -> None:
        if self.gl_widget is None or self.gl_widget.core is None:
            self.logMessage.emit("尚未加载仿真模型，无法叠加相机点云", "WARN")
            return
        try:
            self.gl_widget.set_camera_point_cloud_overlay(points_m, colors)
        except Exception as exc:
            self.logMessage.emit(f"相机点云叠加失败：{exc}", "WARN")
            return
        self.gl_widget.update()
        drawn = int(getattr(self.gl_widget, "_last_point_cloud_drawn", 0))
        total = int(getattr(self.gl_widget, "_last_point_cloud_total", len(points_m)))
        if drawn == 0 and total > 0:
            self.logMessage.emit(
                f"相机点云已载入 {total} 点，等待首帧绘制（若仍无显示将自动回退装饰球）",
                "INFO",
            )
        else:
            self.logMessage.emit(
                f"已将相机点云叠加到仿真：{total} 点，本帧绘制 {drawn} 点",
                "INFO",
            )

    def clear_camera_point_cloud_overlay(self) -> None:
        if self.gl_widget is None:
            return
        self.gl_widget.clear_camera_point_cloud_overlay()
        self.logMessage.emit("已清除仿真中的相机点云叠加", "INFO")

    def current_camera_point_cloud_points_m(self) -> np.ndarray | None:
        if self.gl_widget is None:
            return None
        points = getattr(self.gl_widget, "camera_point_cloud_points", None)
        if points is None:
            return None
        arr = np.asarray(points, dtype=np.float64)
        if arr.ndim != 2 or arr.shape[1] != 3 or len(arr) == 0:
            return None
        return arr.copy()

    def set_weld_line_overlay(
        self,
        lines_m: list[np.ndarray],
        *,
        log: bool = True,
    ) -> None:
        if self.gl_widget is None or self.gl_widget.core is None:
            return
        self.gl_widget.set_weld_line_overlay(lines_m)
        if log:
            self.logMessage.emit(f"已显示 {len(lines_m)} 条焊缝线", "INFO")

    def clear_weld_line_overlay(self, *, log: bool = True) -> None:
        if self.gl_widget is None:
            return
        self.gl_widget.clear_weld_line_overlay()
        if log:
            self.logMessage.emit("已清除仿真焊缝线", "INFO")

    def apply_simulation_joint_targets_degrees(self, degrees: object) -> None:
        """仿真测试：将当前已加载模型的关节设为目标角（度），仅前 6 轴与界面一致。"""
        import math

        if self.gl_widget is None or self.gl_widget.core is None:
            self.logMessage.emit("尚未加载仿真模型，无法设置关节。", "WARN")
            return
        if not isinstance(degrees, (tuple, list)) or len(degrees) != 6:
            self.logMessage.emit("仿真关节测试：需要 6 个角度（度）。", "WARN")
            return
        core = self.gl_widget.core
        off = core.qpos_offset
        full = np.asarray(
            core.data.qpos[off : off + core.num_joints],
            dtype=np.float64,
        ).copy()
        for i in range(min(6, core.num_joints)):
            full[i] = math.radians(float(degrees[i]))
        had_mirror = bool(core.mirror_real_robot)
        core.apply_simulation_joint_targets_radians(full)
        if had_mirror:
            self._mirror_real_robot_desired = False
            self.gl_widget.set_mirror_real_robot(False)
            self.realRobotMirrorDisabledForSimTest.emit()
            self.logMessage.emit(
                "已自动关闭「实机关节同步」，避免覆盖手动测试姿态。",
                "WARN",
            )
        if self._mirror_tcp_desired:
            self._mirror_tcp_desired = False
            self.realRobotTcpMirrorDisabledForSimTest.emit()
            self.logMessage.emit("仿真关节测试：已自动关闭「实机 TCP 同步」。", "WARN")
        self.logMessage.emit(
            "仿真机器人已运动到目标姿态，并保持当前状态。",
            "INFO",
        )
        self.set_paused(True, log=False)
        self.simulationPauseStateChanged.emit(True)

    def run_weld_preview(self) -> None:
        if self.gl_widget is None or self.gl_widget.core is None:
            self.logMessage.emit("尚未加载机器人，无法执行轨迹仿真", "WARN")
            return
        try:
            self.gl_widget.core.set_scenario("trajectory")
            self.logMessage.emit("已切换到轨迹演示，可作为焊接路径预览基础", "INFO")
        except Exception as exc:
            self.logMessage.emit(f"轨迹仿真启动失败：{exc}", "ERROR")

    def run_weld_line_preview(
        self,
        line_m: np.ndarray,
        pose_guide: WeldPoseGuide | None = None,
    ) -> bool:
        if self.gl_widget is None or self.gl_widget.core is None:
            self.logMessage.emit("尚未加载机器人，无法执行焊缝仿真", "WARN")
            return False
        if self.gl_widget.core.mirror_real_robot:
            self._mirror_real_robot_desired = False
            self.gl_widget.set_mirror_real_robot(False)
            self.realRobotMirrorDisabledForSimTest.emit()
            self.logMessage.emit("焊缝仿真：已自动关闭实机关节同步，避免覆盖仿真轨迹。", "WARN")
        if self._mirror_tcp_desired:
            self._mirror_tcp_desired = False
            self.realRobotTcpMirrorDisabledForSimTest.emit()
            self.logMessage.emit("焊缝仿真：已自动关闭实机 TCP 同步，避免覆盖仿真轨迹。", "WARN")
        try:
            ok, message = self.gl_widget.run_weld_line_preview(line_m, pose_guide)
        except Exception as exc:  # noqa: BLE001
            self.logMessage.emit(f"焊缝仿真启动失败：{exc}", "ERROR")
            return False
        if ok:
            self.set_paused(False, log=False)
            self.simulationPauseStateChanged.emit(False)
        self.logMessage.emit(message, "INFO" if ok else "WARN")
        return ok

    def tcp_trajectory_points(self, *, count: int = 80) -> np.ndarray:
        if self.gl_widget is None or self.gl_widget.core is None:
            return self._fallback_trajectory()

        core = self.gl_widget.core
        model = core.model
        data = core.data
        try:
            import mujoco

            site_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "attachment_site")
            if site_id >= 0:
                center = np.array(data.site_xpos[site_id], dtype=np.float64)
            else:
                center = np.array(data.xpos[-1], dtype=np.float64)
        except Exception:
            center = np.array([0.35, 0.0, 0.35], dtype=np.float64)

        if getattr(self.gl_widget, "path_markers", None):
            pts = np.asarray(self.gl_widget.path_markers, dtype=np.float64)
            if pts.ndim == 2 and pts.shape[1] == 3 and len(pts) >= 2:
                return pts

        t = np.linspace(0.0, 1.0, count)
        return np.column_stack([
            center[0] + 0.18 * (t - 0.5),
            center[1] + 0.06 * np.sin(t * np.pi * 2.0),
            center[2] + 0.04 * np.sin(t * np.pi),
        ])

    def _fallback_trajectory(self) -> np.ndarray:
        t = np.linspace(0.0, 1.0, 80)
        return np.column_stack([
            0.25 + 0.35 * t,
            0.08 * np.sin(t * np.pi * 2.0),
            0.32 + 0.05 * np.sin(t * np.pi),
        ])
