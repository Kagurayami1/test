#!/usr/bin/env python3
"""
MuJoCo 机器人仿真自动化演示脚本
自动演示软件的所有功能，配合录屏使用
"""

import sys
import time
import math
from pathlib import Path
from typing import List, Optional, Callable
from dataclasses import dataclass
from enum import Enum

import numpy as np

# PySide6 imports
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QSlider, QLabel, QGroupBox, QComboBox, QFrame,
    QSizePolicy, QGridLayout, QSpacerItem, QMessageBox,
    QScrollArea, QDoubleSpinBox, QListWidget, QListWidgetItem,
    QDialog, QTextEdit, QProgressBar
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QSize, QThread, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import (
    QAction, QActionGroup, QKeySequence,
    QFont, QPalette, QColor, QKeyEvent, QSurfaceFormat, QGuiApplication,
    QCloseEvent
)
from PySide6.QtOpenGLWidgets import QOpenGLWidget

# Import the main window
from .robot_demo_pyside6 import MainWindow, AVAILABLE_MODELS


class DemoScript:
    """自动化演示脚本"""
    
    def __init__(self, main_window: MainWindow):
        self.main = main_window
        self.gl_widget = main_window.gl_widget
        self.core = None
        self.demo_timer = QTimer(main_window)
        self.demo_timer.timeout.connect(self._run_demo_step)
        self.current_step = 0
        self.demo_steps: List[Callable] = []
        self.is_running = False
        self.step_delay = 3000  # 每步间隔3秒
        
    def setup_demo_sequence(self):
        """设置演示步骤序列"""
        self.demo_steps = [
            # 1. 展示UR5e机械臂基本运动
            self._demo_ur5e_basic,
            # 2. 切换到Franka Panda
            self._demo_switch_to_panda,
            # 3. 切换到KUKA IIWA
            self._demo_switch_to_kuka,
            # 4. 轨迹演示模式
            self._demo_trajectory_mode,
            # 5. 抓取放置模式
            self._demo_pick_place_mode,
            # 6. 路径规划演示
            self._demo_path_planning,
            # 7. 添加障碍物
            self._demo_add_obstacles,
            # 8. 带障碍物的路径规划
            self._demo_planning_with_obstacles,
            # 9. 切换到Go2四足机器人
            self._demo_switch_to_go2,
            # 10. 四足步态调节
            self._demo_go2_gait,
            # 11. 切换到Spot
            self._demo_switch_to_spot,
            # 12. 最终总结
            self._demo_final_summary,
        ]
        self.current_step = 0
        
    def start(self):
        """开始自动演示"""
        if self.is_running:
            return
        self.is_running = True
        self.setup_demo_sequence()
        self.main.show()
        self.main.raise_()
        self.main.activateWindow()
        # 延迟2秒开始，等待窗口完全显示
        QTimer.singleShot(2000, self._start_demo_sequence)
        
    def _start_demo_sequence(self):
        """启动演示序列"""
        print("[演示] 开始自动演示序列...")
        self._run_demo_step()
        
    def stop(self):
        """停止演示"""
        self.demo_timer.stop()
        self.is_running = False
        print("[演示] 演示已停止")
        
    def _run_demo_step(self):
        """执行当前演示步骤"""
        if self.current_step >= len(self.demo_steps):
            print("[演示] 所有演示步骤已完成！")
            self.is_running = False
            return
            
        step_func = self.demo_steps[self.current_step]
        step_name = step_func.__name__
        print(f"[演示] 步骤 {self.current_step + 1}/{len(self.demo_steps)}: {step_name}")
        
        try:
            step_func()
        except Exception as e:
            print(f"[演示] 步骤执行出错: {e}")
            
        self.current_step += 1
        # 设置下一步的定时器
        if self.current_step < len(self.demo_steps):
            self.demo_timer.start(self.step_delay)
        else:
            print("[演示] 演示完成！")
            self.is_running = False
            
    # ==================== 演示步骤实现 ====================
    
    def _demo_ur5e_basic(self):
        """步骤1: UR5e机械臂基本运动演示"""
        print("  → 展示UR5e机械臂基本运动")
        # 切换到手动控制模式
        self.main._on_scene_menu("manual")
        # 调整几个关节角度
        if self.gl_widget.core:
            core = self.gl_widget.core
            # 设置几个关节的目标角度
            targets = [0.5, -0.3, 0.8, -0.5, 0.3, 0.2]
            for i, target in enumerate(targets[:core.num_joints]):
                if i < core.num_joints:
                    core.control_state.manual_targets[i] = target
                    core.data.qpos[core.qpos_offset + i] = target
            # 前进几步仿真
            for _ in range(30):
                mujoco.mj_step(core.model, core.data)
            self.gl_widget.update()
            
    def _demo_switch_to_panda(self):
        """步骤2: 切换到Franka Panda"""
        print("  → 切换到Franka Panda机械臂")
        self.main.load_model("panda")
        # 切换到手动模式
        self.main._on_scene_menu("manual")
        
    def _demo_switch_to_kuka(self):
        """步骤3: 切换到KUKA IIWA"""
        print("  → 切换到KUKA IIWA机械臂")
        self.main.load_model("kuka")
        # 切换到手动模式
        self.main._on_scene_menu("manual")
        
    def _demo_trajectory_mode(self):
        """步骤4: 轨迹演示模式"""
        print("  → 切换到轨迹演示模式")
        self.main._on_scene_menu("trajectory")
        # 提高速度
        self.main.speed_slider.setValue(200)  # 2倍速
        
    def _demo_pick_place_mode(self):
        """步骤5: 抓取放置模式"""
        print("  → 切换到抓取放置演示模式")
        self.main._on_scene_menu("pick")
        # 恢复正常速度
        self.main.speed_slider.setValue(100)  # 1倍速
        
    def _demo_path_planning(self):
        """步骤6: 路径规划演示"""
        print("  → 演示RRT-Connect路径规划")
        # 确保在UR5e模式下
        self.main.load_model("jaka_A5")
        self.main._on_scene_menu("manual")
        
        if self.gl_widget.core:
            core = self.gl_widget.core
            # 设置起点（当前位置）
            self.main._on_set_start()
            # 移动机械臂到新位置作为终点
            targets = [-0.8, 0.5, -0.6, 1.0, -0.3, 0.4]
            for i, target in enumerate(targets[:core.num_joints]):
                if i < core.num_joints:
                    core.control_state.manual_targets[i] = target
                    core.data.qpos[core.qpos_offset + i] = target
            mujoco.mj_forward(core.model, core.data)
            self.gl_widget.update()
            # 设置终点
            QTimer.singleShot(500, self.main._on_set_goal)
            # 开始规划
            QTimer.singleShot(1500, self.main._on_plan)
            
    def _demo_add_obstacles(self):
        """步骤7: 添加障碍物"""
        print("  → 添加障碍物到场景")
        # 打开障碍物管理器
        self.main._show_obstacle_manager()
        # 添加预设障碍物
        QTimer.singleShot(500, self.main._on_add_preset_obstacle)
        
    def _demo_planning_with_obstacles(self):
        """步骤8: 带障碍物的路径规划"""
        print("  → 演示带障碍物的路径规划")
        # 设置新的起点和终点，绕过障碍物
        if self.gl_widget.core:
            core = self.gl_widget.core
            # 设置起点
            targets_start = [0.5, -0.5, 0.3, -0.8, 0.2, 0.1]
            for i, target in enumerate(targets_start[:core.num_joints]):
                if i < core.num_joints:
                    core.control_state.manual_targets[i] = target
                    core.data.qpos[core.qpos_offset + i] = target
            mujoco.mj_forward(core.model, core.data)
            self.main._on_set_start()
            # 设置终点
            QTimer.singleShot(500, lambda: self._set_goal_and_plan())
            
    def _set_goal_and_plan(self):
        """设置终点并开始规划"""
        if self.gl_widget.core:
            core = self.gl_widget.core
            targets_goal = [-0.8, 0.4, -0.5, 0.9, -0.4, 0.3]
            for i, target in enumerate(targets_goal[:core.num_joints]):
                if i < core.num_joints:
                    core.control_state.manual_targets[i] = target
                    core.data.qpos[core.qpos_offset + i] = target
            mujoco.mj_forward(core.model, core.data)
            self.gl_widget.update()
            self.main._on_set_goal()
            QTimer.singleShot(500, self.main._on_plan)
            
    def _demo_switch_to_go2(self):
        """步骤9: 切换到Go2四足机器人"""
        print("  → 切换到Unitree Go2四足机器人")
        self.main.load_model("go2")
        # 切换到轨迹模式展示运动
        self.main._on_scene_menu("trajectory")
        
    def _demo_go2_gait(self):
        """步骤10: 四足步态调节"""
        print("  → 演示四足步态幅度调节")
        # 调节步态幅度
        self.main.gait_slider.setValue(150)  # 1.5倍
        QTimer.singleShot(2000, lambda: self.main.gait_slider.setValue(120))  # 1.2倍
        
    def _demo_switch_to_spot(self):
        """步骤11: 切换到Spot"""
        print("  → 切换到Boston Dynamics Spot")
        self.main.load_model("spot")
        self.main._on_scene_menu("trajectory")
        
    def _demo_final_summary(self):
        """步骤12: 最终总结"""
        print("  → 演示完成，回到UR5e")
        self.main.load_model("jaka_A5")
        self.main._on_scene_menu("manual")
        # 重置所有状态
        self.main.on_reset_clicked()
        print("[演示] 所有功能演示完成！")


class AutoDemoWindow(QMainWindow):
    """
    自动演示控制窗口
    嵌入主窗口并提供演示控制
    """
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MuJoCo 机器人仿真 - 自动演示模式")
        self.setMinimumSize(1400, 900)
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局 - 水平分割
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 左侧：主仿真窗口
        self.main_window = MainWindow()
        self.main_window.setParent(None)  # 解除原父子关系
        # 我们不需要显示单独的MainWindow，而是将其部件嵌入
        
        # 重新创建主窗口内容
        self._setup_main_simulation()
        
        # 右侧：演示控制面板
        self.control_panel = self._create_demo_panel()
        main_layout.addWidget(self.control_panel, stretch=0)
        
        # 创建演示脚本
        self.demo = DemoScript(self)
        
        # 窗口居中
        self._center_window()
        
    def _setup_main_simulation(self):
        """设置主仿真区域"""
        # 从robot_demo_pyside6导入必要的组件
        from .robot_demo_pyside6 import MuJoCoGLWidget, MainWindow
        
        # 创建仿真部件容器
        sim_container = QWidget()
        sim_layout = QVBoxLayout(sim_container)
        sim_layout.setContentsMargins(0, 0, 0, 0)
        
        # 创建GL部件
        self.gl_widget = MuJoCoGLWidget()
        sim_layout.addWidget(self.gl_widget)
        
        # 添加到主布局
        self.layout().addWidget(sim_container, stretch=1)
        
        # 初始化仿真
        self._init_simulation()
        
    def _init_simulation(self):
        """初始化仿真"""
        import mujoco
        from .robot_demo_pyside6 import AVAILABLE_MODELS, resolve_model_xml_with_scene_floor
        
        asset_root = Path(__file__).parent / "assets"
        model_key = "ur5e"
        model_config = AVAILABLE_MODELS[model_key]
        asset_path = asset_root / model_config["xml_file"]
        
        if asset_path.exists():
            xml_path = resolve_model_xml_with_scene_floor(asset_path, model_key)
            self.gl_widget.initialize_simulation(xml_path, model_config, model_key)
            
    def _create_demo_panel(self) -> QWidget:
        """创建演示控制面板"""
        panel = QFrame()
        panel.setFixedWidth(350)
        panel.setStyleSheet("""
            QFrame {
                background-color: #1e1e24;
                border-left: 1px solid #3a3a45;
            }
        """)
        
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)
        
        # 标题
        title = QLabel("自动演示控制")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #ffffff;")
        layout.addWidget(title)
        
        # 演示说明
        desc = QLabel("点击下方按钮开始自动演示所有功能")
        desc.setStyleSheet("color: #888; font-size: 12px;")
        desc.setWordWrap(True)
        layout.addWidget(desc)
        
        layout.addSpacing(20)
        
        # 控制按钮
        self.start_btn = QPushButton("▶ 开始演示")
        self.start_btn.setStyleSheet("""
            QPushButton {
                background-color: #2a6e3f;
                color: #ffffff;
                font-size: 16px;
                font-weight: bold;
                padding: 15px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #358750;
            }
        """)
        self.start_btn.clicked.connect(self._on_start_demo)
        layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("⏹ 停止演示")
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #8a2a2a;
                color: #ffffff;
                font-size: 14px;
                padding: 12px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #a03030;
            }
        """)
        self.stop_btn.clicked.connect(self._on_stop_demo)
        self.stop_btn.setEnabled(False)
        layout.addWidget(self.stop_btn)
        
        layout.addSpacing(20)
        
        # 演示进度
        progress_group = QGroupBox("演示进度")
        progress_layout = QVBoxLayout()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 12)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #3a3a45;
                border-radius: 4px;
                text-align: center;
                color: #fff;
            }
            QProgressBar::chunk {
                background-color: #4a9eff;
                border-radius: 4px;
            }
        """)
        progress_layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #aaa; font-size: 11px;")
        self.status_label.setWordWrap(True)
        progress_layout.addWidget(self.status_label)
        
        progress_group.setLayout(progress_layout)
        layout.addWidget(progress_group)
        
        layout.addSpacing(20)
        
        # 演示步骤列表
        steps_group = QGroupBox("演示步骤")
        steps_layout = QVBoxLayout()
        
        self.steps_text = QTextEdit()
        self.steps_text.setReadOnly(True)
        self.steps_text.setMaximumHeight(200)
        self.steps_text.setStyleSheet("""
            QTextEdit {
                background-color: #25252b;
                color: #ccc;
                border: 1px solid #3a3a45;
                font-size: 11px;
            }
        """)
        self.steps_text.setPlainText("""
演示步骤预览：

1. UR5e基本运动演示
2. 切换到Franka Panda
3. 切换到KUKA IIWA
4. 轨迹演示模式
5. 抓取放置模式
6. 路径规划演示
7. 添加障碍物
8. 带障碍物规划
9. 切换到Go2四足
10. 四足步态调节
11. 切换到Spot
12. 演示总结
        """)
        steps_layout.addWidget(self.steps_text)
        
        steps_group.setLayout(steps_layout)
        layout.addWidget(steps_group)
        
        layout.addStretch()
        
        # 底部信息
        info = QLabel("提示：演示过程中请勿手动操作")
        info.setStyleSheet("color: #666; font-size: 10px;")
        info.setAlignment(Qt.AlignCenter)
        layout.addWidget(info)
        
        return panel
        
    def _center_window(self):
        """窗口居中显示"""
        screen = QGuiApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = geo.x() + max(0, (geo.width() - self.width()) // 2)
            y = geo.y() + max(0, (geo.height() - self.height()) // 2)
            self.move(x, y)
            
    def _on_start_demo(self):
        """开始演示"""
        self.demo.start()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status_label.setText("演示进行中...")
        
    def _on_stop_demo(self):
        """停止演示"""
        self.demo.stop()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("演示已停止")
        self.progress_bar.setValue(0)
        
    def closeEvent(self, event: QCloseEvent):
        """关闭窗口时停止演示"""
        self.demo.stop()
        event.accept()


def main():
    """主函数"""
    # 设置应用属性
    QApplication.setAttribute(Qt.AA_UseDesktopOpenGL, True)
    
    fmt = QSurfaceFormat()
    fmt.setDepthBufferSize(24)
    fmt.setStencilBufferSize(8)
    QSurfaceFormat.setDefaultFormat(fmt)
    
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # 创建并显示自动演示窗口
    window = AutoDemoWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
