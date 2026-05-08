from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QStackedLayout, QWidget

from welding_app.config import ASSET_ROOT


class SimulationView(QWidget):
    logMessage = Signal(str, str)
    modelLoaded = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.asset_root = ASSET_ROOT
        self.current_model_key: str | None = None
        self.gl_widget = None

        self._layout = QStackedLayout(self)
        self.placeholder = QLabel("3D 机器人焊接仿真视图")
        self.placeholder.setStyleSheet(
            "background:#0b0f14; color:#637386; font-size:20px; border:1px solid #26313b;"
        )
        self.placeholder.setMinimumSize(640, 420)
        self.placeholder.setAlignment(QtAlignmentCenter())
        self._layout.addWidget(self.placeholder)

    def _ensure_gl_widget(self):
        if self.gl_widget is not None:
            return self.gl_widget
        from welding_app.backend.simulation.robot_demo_pyside6 import MuJoCoGLWidget

        self.gl_widget = MuJoCoGLWidget()
        self.gl_widget.setMinimumSize(640, 420)
        self._layout.addWidget(self.gl_widget)
        return self.gl_widget

    def load_model(self, model_key: str) -> None:
        from welding_app.backend.simulation.interactive_arm_demo import AVAILABLE_MODELS
        from welding_app.backend.simulation.scene_floor_runtime import resolve_model_xml_with_scene_floor

        try:
            config = AVAILABLE_MODELS[model_key]
        except KeyError:
            self.logMessage.emit(f"未知机器人模型：{model_key}", "ERROR")
            return

        model_path = self.asset_root / config["xml_file"]
        try:
            gl_widget = self._ensure_gl_widget()
            xml_path = resolve_model_xml_with_scene_floor(model_path, model_key)
            if gl_widget.core is None:
                gl_widget.initialize_simulation(xml_path, config, model_key)
            else:
                gl_widget.switch_model(xml_path, config, model_key)
            self.current_model_key = model_key
            self._layout.setCurrentWidget(gl_widget)
            gl_widget.setFocus()
            self.modelLoaded.emit(model_key)
            self.logMessage.emit(f"已加载机器人模型：{model_key}", "INFO")
        except Exception as exc:
            self.logMessage.emit(f"加载模型失败：{exc}", "ERROR")

    def reset_simulation(self) -> None:
        if self.gl_widget is None:
            self.logMessage.emit("尚未加载机器人，无法复位", "WARN")
            return
        core = self.gl_widget.core
        if core is None:
            self.logMessage.emit("尚未加载机器人，无法复位", "WARN")
            return
        core.reset()
        self.gl_widget.update()
        self.logMessage.emit("仿真已复位", "INFO")

    def set_paused(self, paused: bool) -> None:
        if self.gl_widget is None:
            self.logMessage.emit("尚未加载机器人，无法切换暂停状态", "WARN")
            return
        core = self.gl_widget.core
        if core is None:
            self.logMessage.emit("尚未加载机器人，无法切换暂停状态", "WARN")
            return
        core.control_state.paused = paused
        self.gl_widget.update()
        self.logMessage.emit("仿真暂停" if paused else "仿真继续", "INFO")

    def run_weld_preview(self) -> None:
        if self.gl_widget is None:
            self.logMessage.emit("尚未加载机器人，无法执行轨迹仿真", "WARN")
            return
        core = self.gl_widget.core
        if core is None:
            self.logMessage.emit("尚未加载机器人，无法执行轨迹仿真", "WARN")
            return
        try:
            core.set_scenario("trajectory")
            self.logMessage.emit("已切换到轨迹演示，可作为焊接路径预览基础", "INFO")
        except Exception as exc:
            self.logMessage.emit(f"轨迹仿真启动失败：{exc}", "ERROR")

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
        pts = np.column_stack([
            center[0] + 0.18 * (t - 0.5),
            center[1] + 0.06 * np.sin(t * np.pi * 2.0),
            center[2] + 0.04 * np.sin(t * np.pi),
        ])
        return pts

    def _fallback_trajectory(self) -> np.ndarray:
        t = np.linspace(0.0, 1.0, 80)
        return np.column_stack([
            0.25 + 0.35 * t,
            0.08 * np.sin(t * np.pi * 2.0),
            0.32 + 0.05 * np.sin(t * np.pi),
        ])


def QtAlignmentCenter():
    from PySide6.QtCore import Qt

    return Qt.AlignmentFlag.AlignCenter
