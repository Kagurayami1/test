#!/usr/bin/env python3
"""
MuJoCo 机器人仿真 - 自动化演示控制器
嵌入到主程序中，通过定时器自动执行演示步骤
"""

import time
from typing import List, Callable, Optional
from PySide6.QtCore import QTimer, QObject
from PySide6.QtWidgets import (
    QPushButton, QVBoxLayout, QHBoxLayout, QLabel, 
    QGroupBox, QTextEdit, QProgressBar, QMessageBox
)
import mujoco


class DemoController(QObject):
    """
    自动化演示控制器
    通过定时器序列执行所有功能的自动演示
    """
    
    def __init__(self, main_window):
        super().__init__(main_window)
        self.main = main_window
        self.gl_widget = main_window.gl_widget
        
        # 演示状态
        self.is_running = False
        self.current_step = 0
        self.demo_timer = QTimer(self)
        self.demo_timer.timeout.connect(self._execute_step)
        self.step_delay = 4000  # 每步4秒（给 viewer 足够时间看清）
        
        # 演示步骤列表
        self.steps: List[dict] = []
        self._build_steps()
        
    def _build_steps(self):
        """构建演示步骤列表"""
        self.steps = [
            {"name": "UR5e基本运动", "func": self._step_ur5e_basic, "desc": "展示UR5e机械臂各关节运动"},
            {"name": "切换到Panda", "func": self._step_panda, "desc": "加载Franka Panda机械臂"},
            {"name": "轨迹演示", "func": self._step_trajectory, "desc": "周期性轨迹运动展示"},
            {"name": "抓取放置", "func": self._step_pick_place, "desc": "模拟抓取与放置流程"},
            {"name": "路径规划", "func": self._step_path_planning, "desc": "RRT-Connect规划演示"},
            {"name": "添加障碍物", "func": self._step_add_obstacles, "desc": "在场景中添加障碍物"},
            {"name": "带障规划", "func": self._step_plan_with_obstacles, "desc": "绕过障碍物的路径规划"},
            {"name": "Go2四足机器人", "func": self._step_go2, "desc": "Unitree Go2四足运动"},
            {"name": "步态调节", "func": self._step_gait_adjust, "desc": "调节四足步态幅度"},
            {"name": "Spot机器人", "func": self._step_spot, "desc": "Boston Dynamics Spot展示"},
            {"name": "完成总结", "func": self._step_summary, "desc": "演示结束，回到UR5e"},
        ]
        
    def create_control_panel(self) -> QGroupBox:
        """创建演示控制面板"""
        group = QGroupBox("自动演示")
        layout = QVBoxLayout()
        layout.setSpacing(10)
        
        # 说明标签
        self.info_label = QLabel("点击下方按钮开始自动演示所有功能")
        self.info_label.setStyleSheet("color: #888; font-size: 11px;")
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)
        
        # 控制按钮
        btn_layout = QHBoxLayout()
        
        self.start_btn = QPushButton("▶ 开始演示")
        self.start_btn.setStyleSheet("""
            QPushButton {
                background-color: #2a6e3f;
                color: #ffffff;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton:hover { background-color: #358750; }
            QPushButton:disabled { background-color: #333; color: #666; }
        """)
        self.start_btn.clicked.connect(self.start)
        btn_layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("⏹ 停止")
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #8a2a2a;
                color: #ffffff;
                padding: 8px;
            }
            QPushButton:hover { background-color: #a03030; }
            QPushButton:disabled { background-color: #333; color: #666; }
        """)
        self.stop_btn.clicked.connect(self.stop)
        self.stop_btn.setEnabled(False)
        btn_layout.addWidget(self.stop_btn)
        
        layout.addLayout(btn_layout)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, len(self.steps))
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%v/%m %p%")
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #3a3a45;
                border-radius: 4px;
                text-align: center;
                color: #fff;
                font-size: 11px;
            }
            QProgressBar::chunk {
                background-color: #4a9eff;
                border-radius: 4px;
            }
        """)
        layout.addWidget(self.progress_bar)
        
        # 当前步骤显示
        self.current_step_label = QLabel("当前: 未开始")
        self.current_step_label.setStyleSheet("color: #4a9eff; font-size: 11px;")
        layout.addWidget(self.current_step_label)
        
        # 步骤预览
        steps_preview = QTextEdit()
        steps_preview.setReadOnly(True)
        steps_preview.setMaximumHeight(120)
        steps_preview.setStyleSheet("""
            QTextEdit {
                background-color: #25252b;
                color: #aaa;
                border: 1px solid #3a3a45;
                font-size: 10px;
            }
        """)
        preview_text = "演示步骤:\n"
        for i, step in enumerate(self.steps, 1):
            preview_text += f"{i}. {step['name']} - {step['desc']}\n"
        steps_preview.setPlainText(preview_text)
        layout.addWidget(steps_preview)
        
        group.setLayout(layout)
        return group
        
    def start(self):
        """开始自动演示"""
        if self.is_running:
            return
            
        self.is_running = True
        self.current_step = 0
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.info_label.setText("演示进行中，请勿手动操作...")
        self.progress_bar.setValue(0)
        
        print("[演示] ========== 开始自动演示 ==========")
        # 延迟1秒后开始第一步
        QTimer.singleShot(1000, self._execute_step)
        
    def stop(self):
        """停止演示"""
        self.demo_timer.stop()
        self.is_running = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.info_label.setText("演示已停止，点击开始重新演示")
        self.current_step_label.setText("当前: 已停止")
        print("[演示] ========== 演示已停止 ==========")
        
    def _execute_step(self):
        """执行当前步骤"""
        if not self.is_running:
            return
            
        if self.current_step >= len(self.steps):
            self._finish_demo()
            return
            
        step = self.steps[self.current_step]
        self.current_step_label.setText(f"当前: {step['name']}")
        self.progress_bar.setValue(self.current_step)
        
        print(f"[演示] 步骤 {self.current_step + 1}/{len(self.steps)}: {step['name']}")
        
        try:
            step['func']()
        except Exception as e:
            print(f"[演示] 步骤出错: {e}")
            import traceback
            traceback.print_exc()
            
        self.current_step += 1
        
        # 安排下一步
        if self.current_step < len(self.steps):
            self.demo_timer.start(self.step_delay)
        else:
            QTimer.singleShot(self.step_delay, self._finish_demo)
            
    def _finish_demo(self):
        """演示结束"""
        self.progress_bar.setValue(len(self.steps))
        self.current_step_label.setText("当前: 演示完成")
        self.info_label.setText("演示完成！点击开始可重新演示")
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.is_running = False
        print("[演示] ========== 演示完成 ==========")
        
        QMessageBox.information(
            self.main, 
            "演示完成", 
            "所有功能演示已完成！\n\n演示内容：\n" +
            "\n".join([f"{i+1}. {s['name']}" for i, s in enumerate(self.steps)])
        )
        
    # ==================== 演示步骤实现 ====================
    
    def _step_ur5e_basic(self):
        """步骤1: UR5e基本运动演示"""
        # 确保加载UR5e
        if self.main.current_model_key != "ur5e":
            self.main.load_model("jaka_A5")
        
        # 切换到手动模式
        self.main._on_scene_menu("manual")
        
        # 调整关节角度
        if self.gl_widget.core:
            core = self.gl_widget.core
            targets = [0.8, -0.5, 0.6, -0.8, 0.4, 0.3]
            for i, target in enumerate(targets[:core.num_joints]):
                if i < core.num_joints:
                    core.control_state.manual_targets[i] = target
                    core.data.qpos[core.qpos_offset + i] = target
            # 更新仿真
            for _ in range(10):
                mujoco.mj_step(core.model, core.data)
            self.gl_widget.update()
            
    def _step_panda(self):
        """步骤2: 切换到Franka Panda"""
        self.main.load_model("panda")
        self.main._on_scene_menu("manual")
        
        # 稍微调整关节展示运动
        if self.gl_widget.core:
            core = self.gl_widget.core
            targets = [0.5, 0.3, -0.4, -1.0, 0.2, 1.5, 0.0]
            for i, target in enumerate(targets[:core.num_joints]):
                if i < core.num_joints:
                    core.data.qpos[core.qpos_offset + i] = target
            mujoco.mj_forward(core.model, core.data)
            self.gl_widget.update()
            
    def _step_trajectory(self):
        """步骤3: 轨迹演示模式"""
        # 切换到UR5e做轨迹演示
        if self.main.current_model_key != "ur5e":
            self.main.load_model("jaka_A5")
        
        self.main._on_scene_menu("trajectory")
        # 提高速度
        self.main.speed_slider.setValue(200)  # 2倍速
        
    def _step_pick_place(self):
        """步骤4: 抓取放置模式"""
        self.main._on_scene_menu("pick")
        # 恢复正常速度
        self.main.speed_slider.setValue(100)  # 1倍速
        
    def _step_path_planning(self):
        """步骤5: 路径规划演示"""
        # 确保在UR5e手动模式
        if self.main.current_model_key != "ur5e":
            self.main.load_model("jaka_A5")
        self.main._on_scene_menu("manual")
        
        if self.gl_widget.core:
            core = self.gl_widget.core
            
            # 设置起点 - 当前位置
            self.main._on_set_start()
            
            # 移动到新位置作为终点
            QTimer.singleShot(500, lambda: self._set_planning_goal())
            
    def _set_planning_goal(self):
        """设置规划终点"""
        if self.gl_widget.core:
            core = self.gl_widget.core
            targets = [-0.8, 0.4, -0.5, 1.2, -0.3, 0.5]
            for i, target in enumerate(targets[:core.num_joints]):
                if i < core.num_joints:
                    core.data.qpos[core.qpos_offset + i] = target
            mujoco.mj_forward(core.model, core.data)
            self.gl_widget.update()
            
            # 设置终点
            self.main._on_set_goal()
            
            # 开始规划
            QTimer.singleShot(500, self.main._on_plan)
            
    def _step_add_obstacles(self):
        """步骤6: 添加障碍物"""
        # 打开障碍物管理器
        self.main._show_obstacle_manager()
        
        # 添加预设障碍物
        QTimer.singleShot(500, self.main._on_add_preset_obstacle)
        
        # 再添加一个自定义障碍物
        QTimer.singleShot(1500, lambda: self._add_custom_obstacle())
        
    def _add_custom_obstacle(self):
        """添加自定义障碍物"""
        # 设置障碍物参数
        if hasattr(self.main, '_obstacle_dialog') and self.main._obstacle_dialog:
            dlg = self.main._obstacle_dialog
            dlg.obs_shape_combo.setCurrentText("sphere")
            dlg.obs_px.setValue(0.3)
            dlg.obs_py.setValue(0.2)
            dlg.obs_pz.setValue(0.5)
            dlg.obs_sx.setValue(0.1)
            
        # 添加
        QTimer.singleShot(200, self.main._on_add_obstacle)
        
    def _step_plan_with_obstacles(self):
        """步骤7: 带障碍物的路径规划"""
        if self.gl_widget.core:
            core = self.gl_widget.core
            
            # 设置起点
            targets_start = [0.8, -0.6, 0.4, -0.9, 0.3, 0.2]
            for i, target in enumerate(targets_start[:core.num_joints]):
                if i < core.num_joints:
                    core.data.qpos[core.qpos_offset + i] = target
            mujoco.mj_forward(core.model, core.data)
            self.main._on_set_start()
            
            # 设置终点（绕过障碍物）
            QTimer.singleShot(500, lambda: self._set_obstacle_goal())
            
    def _set_obstacle_goal(self):
        """设置带障碍物的终点"""
        if self.gl_widget.core:
            core = self.gl_widget.core
            targets_goal = [-0.9, 0.5, -0.6, 1.0, -0.4, 0.3]
            for i, target in enumerate(targets_goal[:core.num_joints]):
                if i < core.num_joints:
                    core.data.qpos[core.qpos_offset + i] = target
            mujoco.mj_forward(core.model, core.data)
            self.gl_widget.update()
            
            self.main._on_set_goal()
            
            # 开始规划
            QTimer.singleShot(500, self.main._on_plan)
            
            # 执行路径
            QTimer.singleShot(3000, lambda: self._execute_if_planned())
            
    def _execute_if_planned(self):
        """如果规划成功则执行"""
        if self.main.planned_path is not None:
            self.main._on_execute_path()
            
    def _step_go2(self):
        """步骤8: 切换到Go2四足机器人"""
        # 清除障碍物（四足不需要）
        if hasattr(self.main, '_obstacle_dialog') and self.main._obstacle_dialog:
            self.main._on_clear_obstacles()
            
        self.main.load_model("go2")
        self.main._on_scene_menu("trajectory")
        # 恢复速度
        self.main.speed_slider.setValue(100)
        
    def _step_gait_adjust(self):
        """步骤9: 四足步态调节"""
        # 调节步态幅度
        self.main.gait_slider.setValue(180)  # 1.8倍
        
        # 2秒后降低
        QTimer.singleShot(2000, lambda: self.main.gait_slider.setValue(120))
        
    def _step_spot(self):
        """步骤10: 切换到Spot"""
        self.main.load_model("spot")
        self.main._on_scene_menu("trajectory")
        self.main.gait_slider.setValue(100)
        
    def _step_summary(self):
        """步骤11: 演示总结"""
        # 回到UR5e
        self.main.load_model("jaka_A5")
        self.main._on_scene_menu("manual")
        
        # 重置
        self.main.on_reset_clicked()
        
        # 恢复默认速度
        self.main.speed_slider.setValue(100)
