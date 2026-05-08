from __future__ import annotations

import mujoco
import numpy as np
from PySide6.QtCore import QObject, QPoint, QThread, QTimer, Signal, Qt, QSize
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QDoubleSpinBox,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from moveit_gui import kinematics as kin
from moveit_gui.model_loader import build_model
from moveit_gui.planners import PlannerName, PlanResult, densify_joint_path, run_planner
from moveit_gui.rviz_viewport import RvizStyleViewport


class _PlanWorker(QObject):
    finished = Signal(object)

    def __init__(
        self,
        model: mujoco.MjModel,
        planner: PlannerName,
        segments: list[tuple[np.ndarray, np.ndarray]],
        max_iter: int,
        step: float,
        prm_samples: int,
        prm_radius: float,
        seed: int,
    ):
        super().__init__()
        self.model = model
        self.planner = planner
        self.segments = segments
        self.max_iter = max_iter
        self.step = step
        self.prm_samples = prm_samples
        self.prm_radius = prm_radius
        self.seed = seed

    def run(self) -> None:
        data = mujoco.MjData(self.model)
        lo, hi = kin.joint_bounds(self.model)

        def valid(q: np.ndarray) -> bool:
            return kin.is_collision_free(self.model, data, q)

        full: list[np.ndarray] = []
        msg_parts: list[str] = []
        s = self.seed
        for a, b in self.segments:
            kwargs: dict = {"seed": s}
            s += 7
            if self.planner == "PRM":
                kwargs["n_samples"] = self.prm_samples
                kwargs["radius"] = self.prm_radius
            else:
                kwargs["max_iter"] = self.max_iter
                kwargs["step"] = self.step
            res: PlanResult = run_planner(
                self.planner, a, b, valid, lo, hi, **kwargs
            )
            if not res.success:
                self.finished.emit((False, res.message, None))
                return
            msg_parts.append(res.message or "ok")
            if not full:
                full.extend(res.waypoints)
            else:
                full.extend(res.waypoints[1:])
        self.finished.emit((True, "; ".join(msg_parts), full))


class _VtkSideBarOverlay(QWidget):
    """VTK 外层容器：仅负责把 RvizStyleViewport 铺满；浮动条在视口内部叠在 VTK 上。"""

    def __init__(self) -> None:
        super().__init__()
        self._viewport: QWidget | None = None

    def set_viewport(self, viewport: QWidget) -> None:
        self._viewport = viewport
        viewport.setParent(self)
        viewport.show()
        self._relayout_children()

    def replace_viewport(self, viewport: QWidget) -> None:
        if self._viewport is not None:
            self._viewport.setParent(None)
            self._viewport.deleteLater()
        self._viewport = viewport
        viewport.setParent(self)
        viewport.show()
        self._relayout_children()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout_children()

    def _relayout_children(self) -> None:
        w, h = self.width(), max(self.height(), 1)
        if self._viewport is not None:
            self._viewport.setGeometry(0, 0, w, h)


class VtkFloatingToolbar(QFrame):
    """叠在 VTK 左上角：透明底 + 半透明悬停按钮。"""

    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main)
        self.setObjectName("vtkFloatingToolbar")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(
            "QFrame#vtkFloatingToolbar { background: transparent; border: none; }"
            "QFrame#vtkFloatingToolbar QToolButton {"
            "  color: #e8eaed;"
            "  text-align: left;"
            "  padding: 5px 8px;"
            "  border: none;"
            "  border-radius: 4px;"
            "  background-color: transparent;"
            "}"
            "QFrame#vtkFloatingToolbar QToolButton:hover { background-color: rgba(60, 64, 72, 0.55); }"
            "QFrame#vtkFloatingToolbar QToolButton:pressed { background-color: rgba(80, 86, 96, 0.65); }"
            "QFrame#vtkFloatingToolbar QToolButton:disabled { color: rgba(232, 234, 237, 0.38); }"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(3)

        style = main.style()
        sp = QStyle.StandardPixmap
        entries: list[tuple[str, str, QStyle.StandardPixmap, object]] = [
            ("回零", "机械臂回到预设 home 位姿", sp.SP_DirHomeIcon, main._home_pose),
            ("添加路径点", "将当前（虚拟/实体）关节位加入路径序列", sp.SP_FileDialogNewFolder, main._add_waypoint),
            ("清空路径点", "清除已添加的路径点", sp.SP_TrashIcon, main._clear_waypoints),
            ("规划", "计算路径并显示绿色轨迹（不移动实体）", sp.SP_ArrowForward, main._start_plan),
            ("执行", "沿已规划路径驱动实体运动", sp.SP_MediaPlay, main._start_execute_path),
        ]

        self._btn_toolbar_plan: QToolButton | None = None
        self._btn_toolbar_exec: QToolButton | None = None
        for text, tip, pix, slot in entries:
            btn = QToolButton()
            btn.setIcon(style.standardIcon(pix))
            btn.setIconSize(QSize(20, 20))
            btn.setText(text)
            btn.setToolTip(f"{text}\n{tip}")
            btn.clicked.connect(slot)
            btn.setAutoRaise(True)
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
            btn.setMinimumHeight(34)
            if text == "规划":
                self._btn_toolbar_plan = btn
            elif text == "执行":
                self._btn_toolbar_exec = btn
                btn.setEnabled(False)
            root.addWidget(btn)

    def sync_plan_exec_enabled(self, *, plan: bool, exec_: bool) -> None:
        """与主窗口「规划 / 执行」按钮的可用状态一致。"""
        if self._btn_toolbar_plan is not None:
            self._btn_toolbar_plan.setEnabled(plan)
        if self._btn_toolbar_exec is not None:
            self._btn_toolbar_exec.setEnabled(exec_)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PathPlanningDemo - 路径规划（VTK / PyVista 三维视图）")
        self._with_obstacle = True
        self._model = build_model(with_obstacle=self._with_obstacle)
        self._data = mujoco.MjData(self._model)
        self._fk_data = mujoco.MjData(self._model)
        self._ik_data = mujoco.MjData(self._model)
        self._site_id = mujoco.mj_name2id(
            self._model, mujoco.mjtObj.mjOBJ_SITE, "attachment_site"
        )
        self._waypoints: list[np.ndarray] = []
        self._last_planned_dense: list[np.ndarray] = []
        self._thread: QThread | None = None
        self._worker: _PlanWorker | None = None
        self._exec_timer = QTimer(self)
        self._exec_timer.timeout.connect(self._execute_path_step)
        self._exec_path: list[np.ndarray] | None = None
        self._exec_idx = 0

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._vtk_toolbar = VtkFloatingToolbar(self)

        self._work_area = QWidget()
        work_lay = QHBoxLayout(self._work_area)
        work_lay.setContentsMargins(0, 0, 0, 0)
        work_lay.setSpacing(0)

        self._viewport = RvizStyleViewport(self._model, self._data)
        self._viewport.configurationChanged.connect(self._on_configuration_changed)
        self._vtk_overlay = _VtkSideBarOverlay()
        self._vtk_overlay.set_viewport(self._viewport)
        work_lay.addWidget(self._vtk_overlay, stretch=1)

        root.addWidget(self._work_area, stretch=1)

        m_view = self.menuBar().addMenu("视图(&V)")
        self._act_show_vtk_scene = QAction("显示 VTK 场景", self)
        self._act_show_vtk_scene.setCheckable(True)
        self._act_show_vtk_scene.setChecked(True)
        self._act_show_vtk_scene.setStatusTip(
            "关闭后隐藏三维画面并停止刷新，左侧快捷按钮与右侧面板仍可使用"
        )
        self._act_show_vtk_scene.toggled.connect(self._on_vtk_scene_visibility_toggled)
        m_view.addAction(self._act_show_vtk_scene)

        self._grp_scene = QGroupBox("场景")
        fl_scene = QFormLayout(self._grp_scene)
        self._chk_obstacle = QCheckBox("启用规划障碍盒")
        self._chk_obstacle.setChecked(True)
        self._chk_obstacle.toggled.connect(self._on_obstacle_toggled)
        fl_scene.addRow(self._chk_obstacle)
        self._chk_drag = QCheckBox(
            "拖拽末端（青绿为虚拟臂，不带动实体；采集路径点用虚拟当前位；Alt+左键旋转）"
        )
        self._chk_drag.toggled.connect(self._viewport.set_drag_ik_enabled)
        fl_scene.addRow(self._chk_drag)

        self._joint_row_names = [
            "肩旋转 shoulder_pan",
            "肩抬升 shoulder_lift",
            "肘 elbow",
            "腕1 wrist_1",
            "腕2 wrist_2",
            "腕3 wrist_3",
        ]

        self._grp_pose_man = QGroupBox("手动 — 关节角（写入实体）")
        fl_pose_man = QFormLayout(self._grp_pose_man)
        self._sp_joint: list[QDoubleSpinBox] = []
        lo0, hi0 = kin.joint_bounds(self._model)
        for i in range(self._model.nq):
            sp = QDoubleSpinBox()
            sp.setRange(float(lo0[i]), float(hi0[i]))
            sp.setDecimals(5)
            sp.setSingleStep(0.02)
            sp.setValue(float(self._data.qpos[i]))
            self._sp_joint.append(sp)
            label = (
                self._joint_row_names[i]
                if i < len(self._joint_row_names)
                else f"关节 {i}"
            )
            fl_pose_man.addRow(label, sp)
        btn_read_j = QPushButton("从实体读取到输入框")
        btn_read_j.clicked.connect(self._read_joints_into_spins)
        fl_pose_man.addRow(btn_read_j)
        btn_apply_j = QPushButton("应用关节角到实体")
        btn_apply_j.clicked.connect(self._apply_manual_joints)
        fl_pose_man.addRow(btn_apply_j)

        self._grp_pose_ee = QGroupBox("手动 — 末端位置（仅位置 IK，写入实体）")
        fl_pose_ee = QFormLayout(self._grp_pose_ee)
        self._sp_ee_x = QDoubleSpinBox()
        self._sp_ee_y = QDoubleSpinBox()
        self._sp_ee_z = QDoubleSpinBox()
        for sp in (self._sp_ee_x, self._sp_ee_y, self._sp_ee_z):
            sp.setRange(-3.0, 3.0)
            sp.setDecimals(5)
            sp.setSingleStep(0.01)
        fl_pose_ee.addRow("目标 X (m)", self._sp_ee_x)
        fl_pose_ee.addRow("目标 Y (m)", self._sp_ee_y)
        fl_pose_ee.addRow("目标 Z (m)", self._sp_ee_z)
        btn_read_ee = QPushButton("从当前末端读取目标 XYZ")
        btn_read_ee.clicked.connect(self._read_ee_into_spins)
        fl_pose_ee.addRow(btn_read_ee)
        btn_apply_ik = QPushButton("IK 求解并应用到实体")
        btn_apply_ik.clicked.connect(self._apply_ee_position_ik)
        fl_pose_ee.addRow(btn_apply_ik)

        self._grp_alg = QGroupBox(
            "规划器（关节空间采样，碰撞检测与 MoveIt/OMPL 思路一致）"
        )
        fl_alg = QFormLayout(self._grp_alg)
        self._combo_planner = QComboBox()
        for n in ("RRT", "RRTConnect", "PRM", "RRTStar"):
            self._combo_planner.addItem(n)
        fl_alg.addRow("算法", self._combo_planner)
        self._sp_max_iter = QSpinBox()
        self._sp_max_iter.setRange(500, 50000)
        self._sp_max_iter.setValue(8000)
        fl_alg.addRow("最大迭代", self._sp_max_iter)
        self._sp_step = QDoubleSpinBox()
        self._sp_step.setRange(0.02, 0.6)
        self._sp_step.setSingleStep(0.02)
        self._sp_step.setValue(0.14)
        fl_alg.addRow("扩展步长", self._sp_step)
        self._sp_prm_n = QSpinBox()
        self._sp_prm_n.setRange(50, 5000)
        self._sp_prm_n.setValue(450)
        fl_alg.addRow("PRM 采样数", self._sp_prm_n)
        self._sp_prm_r = QDoubleSpinBox()
        self._sp_prm_r.setRange(0.1, 1.5)
        self._sp_prm_r.setSingleStep(0.05)
        self._sp_prm_r.setValue(0.4)
        fl_alg.addRow("PRM 连接半径", self._sp_prm_r)

        self._grp_wp = QGroupBox("路径点（关节空间）")
        vb_wp = QVBoxLayout(self._grp_wp)
        self._lbl_wp = QLabel("数量: 0")
        vb_wp.addWidget(self._lbl_wp)
        btn_add = QPushButton("将当前姿态加入路径点")
        btn_add.clicked.connect(self._add_waypoint)
        vb_wp.addWidget(btn_add)
        btn_clear = QPushButton("清空路径点")
        btn_clear.clicked.connect(self._clear_waypoints)
        vb_wp.addWidget(btn_clear)

        hl_pe = QHBoxLayout()
        self._btn_plan = QPushButton("规划")
        self._btn_plan.setToolTip("仅计算路径并在场景中画出绿色轨迹，不移动实体机械臂。")
        self._btn_plan.clicked.connect(self._start_plan)
        hl_pe.addWidget(self._btn_plan)
        self._btn_exec = QPushButton("执行")
        self._btn_exec.setToolTip("沿上次规划成功的密化路径，逐步驱动实体关节运动。")
        self._btn_exec.setEnabled(False)
        self._btn_exec.clicked.connect(self._start_execute_path)
        hl_pe.addWidget(self._btn_exec)

        self._grp_plan_exec = QGroupBox("规划与执行")
        vpe = QVBoxLayout(self._grp_plan_exec)
        vpe.addLayout(hl_pe)

        self._status = QLabel(
            "视角：左键旋转、右键平移、滚轮缩放（RViz/VTK 轨迹球）。"
            " 实体位姿与关节角在 VTK 视图左下角叠加显示。"
            " 「规划」只画绿色轨迹，实体不动；「执行」再沿路径驱动实体。"
            " 勾选拖拽后：左键拖虚拟臂；路径点与规划起点取虚拟当前关节；Alt+左键旋转视角。"
        )
        self._status.setWordWrap(True)
        help_inner = QWidget()
        hil = QVBoxLayout(help_inner)
        hil.setContentsMargins(4, 4, 4, 4)
        hil.addWidget(self._status)
        scr_help = QScrollArea()
        scr_help.setWidgetResizable(True)
        scr_help.setWidget(help_inner)
        scr_help.setMinimumHeight(200)
        self._grp_help = QGroupBox("使用说明")
        hgl = QVBoxLayout(self._grp_help)
        hgl.addWidget(scr_help)

        self._stash = QWidget(self)
        self._stash.hide()
        for gb in (
            self._grp_scene,
            self._grp_pose_man,
            self._grp_pose_ee,
            self._grp_alg,
            self._grp_wp,
            self._grp_plan_exec,
            self._grp_help,
        ):
            gb.setParent(self._stash)
            gb.hide()

        self._feature_dlg = QDialog(self)
        self._feature_dlg.setModal(False)
        self._feature_dlg.setMinimumWidth(400)
        self._feature_dlg_layout = QVBoxLayout(self._feature_dlg)
        self._feature_dlg_layout.setContentsMargins(8, 8, 8, 8)
        self._dlg_content: QWidget | None = None
        self._feature_dlg.finished.connect(self._on_feature_dialog_finished)

        self._side_panel = QFrame()
        self._side_panel.setObjectName("rightIconSidebar")
        self._side_panel.setFixedWidth(56)
        self._side_panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._side_panel.setStyleSheet(
            "QFrame#rightIconSidebar {"
            "  background-color: #2d3138;"
            "  border: none;"
            "  border-left: 1px solid #1a1d22;"
            "}"
            "QFrame#rightIconSidebar QToolButton {"
            "  border: none;"
            "  border-radius: 6px;"
            "  background-color: transparent;"
            "  padding: 4px;"
            "}"
            "QFrame#rightIconSidebar QToolButton:hover { background-color: rgba(80, 86, 96, 0.85); }"
            "QFrame#rightIconSidebar QToolButton:pressed { background-color: rgba(95, 102, 112, 0.9); }"
        )
        strip_lay = QVBoxLayout(self._side_panel)
        strip_lay.setContentsMargins(4, 10, 4, 10)
        strip_lay.setSpacing(6)
        st = self.style()
        sp = QStyle.StandardPixmap

        def add_strip_btn(
            text: str,
            tip: str,
            content: QWidget,
            dlg_title: str,
            pix: QStyle.StandardPixmap,
        ) -> None:
            b = QToolButton()
            b.setToolTip(f"{text}\n{tip}")
            b.setIcon(st.standardIcon(pix))
            b.setIconSize(QSize(24, 24))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            b.setAutoRaise(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedSize(44, 44)
            b.clicked.connect(
                lambda _=False, w=content, t=dlg_title: self._open_feature(w, t)
            )
            strip_lay.addWidget(b, alignment=Qt.AlignmentFlag.AlignHCenter)

        add_strip_btn(
            "场景",
            "规划障碍盒、拖拽虚拟臂",
            self._grp_scene,
            "场景",
            sp.SP_DialogOpenButton,
        )
        add_strip_btn(
            "关节",
            "手动关节角（写入实体）",
            self._grp_pose_man,
            "手动 — 关节角",
            sp.SP_FileDialogInfoView,
        )
        add_strip_btn(
            "末端",
            "末端位置 IK（写入实体）",
            self._grp_pose_ee,
            "手动 — 末端位置",
            sp.SP_ArrowForward,
        )
        add_strip_btn(
            "规划器",
            "算法与采样参数",
            self._grp_alg,
            "规划器参数",
            sp.SP_CommandLink,
        )
        add_strip_btn(
            "路径点",
            "路径点列表与添加/清空",
            self._grp_wp,
            "路径点",
            sp.SP_FileDialogNewFolder,
        )
        add_strip_btn(
            "规划执行",
            "规划轨迹与驱动实体",
            self._grp_plan_exec,
            "规划与执行",
            sp.SP_MediaPlay,
        )
        add_strip_btn(
            "说明",
            "操作说明与状态提示",
            self._grp_help,
            "使用说明",
            sp.SP_MessageBoxInformation,
        )
        strip_lay.addStretch(1)

        work_lay.addWidget(self._side_panel, stretch=0)
        self._viewport.set_floating_toolbars(self._vtk_toolbar, None)

        self._home_pose()

    def _on_vtk_scene_visibility_toggled(self, visible: bool) -> None:
        self._viewport.set_scene_visible(visible)

    def _return_dialog_content_to_stash(self) -> None:
        w = self._dlg_content
        if w is None:
            return
        while self._feature_dlg_layout.count():
            item = self._feature_dlg_layout.takeAt(0)
            ch = item.widget()
            if ch is None:
                continue
            if isinstance(ch, QScrollArea):
                ch.takeWidget()
                ch.deleteLater()
            else:
                ch.setParent(None)
        w.setParent(self._stash)
        w.hide()
        self._dlg_content = None

    def _on_feature_dialog_finished(self) -> None:
        self._return_dialog_content_to_stash()

    def _sync_feature_dialog_geometry(self) -> None:
        """弹窗整体高度与右侧图标栏一致，外框右缘与侧栏左缘对齐。"""
        if not self._feature_dlg.isVisible():
            return
        sp = self._side_panel
        top_left = sp.mapToGlobal(QPoint(0, 0))
        bar_h = max(sp.height(), 200)
        dw = max(420, self._feature_dlg.sizeHint().width())

        # 先按侧栏高度设 client 区，再根据外框与 client 的差值收一次，使外框高度接近 bar_h
        self._feature_dlg.resize(dw, bar_h)
        fr0 = self._feature_dlg.frameGeometry()
        cr0 = self._feature_dlg.geometry()
        extra_h = fr0.height() - cr0.height()
        if extra_h > 0:
            self._feature_dlg.resize(dw, max(bar_h - extra_h, 200))

        fr = self._feature_dlg.frameGeometry()
        x = top_left.x() - fr.width()
        y = top_left.y()
        self._feature_dlg.move(x, y)

        ag = self.screen().availableGeometry() if self.screen() else None
        if ag is not None:
            fr = self._feature_dlg.frameGeometry()
            nx, ny = fr.x(), fr.y()
            if fr.left() < ag.left():
                nx = ag.left()
            if fr.bottom() > ag.bottom():
                ny = ag.bottom() - fr.height()
            if fr.top() < ag.top():
                ny = ag.top()
            if nx != fr.x() or ny != fr.y():
                self._feature_dlg.move(nx, ny)

    def _open_feature(self, w: QWidget, title: str) -> None:
        if self._dlg_content is w and self._feature_dlg.isVisible():
            self._feature_dlg.raise_()
            self._feature_dlg.activateWindow()
            self._sync_feature_dialog_geometry()
            return
        if self._dlg_content is not None:
            self._return_dialog_content_to_stash()
        self._dlg_content = w
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        w.setParent(scroll)
        scroll.setWidget(w)
        self._feature_dlg_layout.addWidget(scroll)
        w.show()
        self._feature_dlg.setWindowTitle(title)
        self._feature_dlg.show()
        self._feature_dlg.raise_()
        self._feature_dlg.activateWindow()
        QTimer.singleShot(0, self._sync_feature_dialog_geometry)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_feature_dialog_geometry()

    def _refresh_joint_spin_ranges(self) -> None:
        lo, hi = kin.joint_bounds(self._model)
        for i in range(min(len(self._sp_joint), self._model.nq)):
            self._sp_joint[i].setRange(float(lo[i]), float(hi[i]))

    def _read_joints_into_spins(self) -> None:
        for i in range(min(len(self._sp_joint), self._model.nq)):
            self._sp_joint[i].setValue(float(self._data.qpos[i]))

    def _read_ee_into_spins(self) -> None:
        mujoco.mj_forward(self._model, self._data)
        p, _eq = kin.site_pose_world(self._model, self._data, self._site_id)
        self._sp_ee_x.setValue(float(p[0]))
        self._sp_ee_y.setValue(float(p[1]))
        self._sp_ee_z.setValue(float(p[2]))

    def _apply_manual_joints(self) -> None:
        lo, hi = kin.joint_bounds(self._model)
        for i in range(self._model.nq):
            v = self._sp_joint[i].value()
            self._data.qpos[i] = float(np.clip(v, lo[i], hi[i]))
        mujoco.mj_forward(self._model, self._data)
        self._viewport.clear_virtual_pose()
        self._read_joints_into_spins()
        self._read_ee_into_spins()
        self._status.setText("已应用手动关节角到实体。")

    def _apply_ee_position_ik(self) -> None:
        target = np.array(
            [self._sp_ee_x.value(), self._sp_ee_y.value(), self._sp_ee_z.value()],
            dtype=np.float64,
        )
        q0 = np.array(self._data.qpos[: self._model.nq], dtype=np.float64)
        self._ik_data.qpos[:] = self._data.qpos
        q, ok = kin.ik_position(
            self._model, self._ik_data, self._site_id, target, q0
        )
        if not ok:
            QMessageBox.warning(
                self,
                "IK 未收敛",
                "数值 IK 未收敛，请调整目标位置或先用关节角接近可行姿态后再试。",
            )
            return
        self._data.qpos[:] = q
        mujoco.mj_forward(self._model, self._data)
        self._viewport.clear_virtual_pose()
        self._read_joints_into_spins()
        self._read_ee_into_spins()
        self._status.setText("已通过末端位置 IK 更新实体。")

    def _home_pose(self) -> None:
        self._stop_execute_path()
        self._viewport.clear_virtual_pose()
        self._data.qpos[:] = [-1.5708, -1.5708, 1.5708, -1.5708, -1.5708, 0.0]
        mujoco.mj_forward(self._model, self._data)
        self._last_planned_dense = []
        self._viewport.set_planned_path(None)
        self._btn_exec.setEnabled(False)
        self._vtk_toolbar.sync_plan_exec_enabled(plan=True, exec_=False)
        self._update_waypoint_overlay()
        self._read_joints_into_spins()
        self._read_ee_into_spins()

    def _on_configuration_changed(self) -> None:
        self._status.setText("关节已更新（拖拽或规划预览）。")

    def _on_obstacle_toggled(self, on: bool) -> None:
        self._with_obstacle = on
        self._rebuild_model()

    def _rebuild_model(self) -> None:
        if self._thread is not None:
            QMessageBox.warning(self, "稍候", "规划进行中，请等待完成后再切换场景。")
            self._chk_obstacle.setChecked(not self._with_obstacle)
            return
        self._stop_execute_path()
        q_backup = np.array(self._data.qpos[: self._model.nq])
        self._model = build_model(with_obstacle=self._with_obstacle)
        self._data = mujoco.MjData(self._model)
        self._site_id = mujoco.mj_name2id(
            self._model, mujoco.mjtObj.mjOBJ_SITE, "attachment_site"
        )
        self._data.qpos[:] = q_backup
        mujoco.mj_forward(self._model, self._data)
        self._fk_data = mujoco.MjData(self._model)
        self._ik_data = mujoco.MjData(self._model)
        self._refresh_joint_spin_ranges()
        self._read_joints_into_spins()
        self._read_ee_into_spins()
        old_vp = self._viewport
        if self._vtk_toolbar.parent() is old_vp:
            self._vtk_toolbar.setParent(self)
        self._viewport = RvizStyleViewport(self._model, self._data)
        self._viewport.configurationChanged.connect(self._on_configuration_changed)
        self._viewport.set_drag_ik_enabled(self._chk_drag.isChecked())
        self._viewport.set_planned_path(self._last_planned_dense or None)
        self._update_waypoint_overlay()
        self._vtk_overlay.replace_viewport(self._viewport)
        self._viewport.set_floating_toolbars(self._vtk_toolbar, None)
        self._viewport.set_scene_visible(self._act_show_vtk_scene.isChecked())

    def _add_waypoint(self) -> None:
        q = self._viewport.get_effective_qpos()
        self._waypoints.append(q)
        self._lbl_wp.setText(f"数量: {len(self._waypoints)}")
        self._update_waypoint_overlay()
        self._status.setText("已添加路径点。")

    def _clear_waypoints(self) -> None:
        self._waypoints.clear()
        self._lbl_wp.setText("数量: 0")
        self._update_waypoint_overlay()

    def _update_waypoint_overlay(self) -> None:
        ee: list[np.ndarray] = []
        for q in self._waypoints:
            p = kin.fk_site(self._model, self._fk_data, q, self._site_id)
            ee.append(p)
        self._viewport.set_waypoint_markers(ee)

    def _start_plan(self) -> None:
        if self._exec_timer.isActive():
            QMessageBox.information(self, "提示", "正在执行路径，请等待完成后再规划。")
            return
        if not self._waypoints:
            QMessageBox.information(self, "提示", "请先添加至少一个路径点。")
            return
        if self._thread is not None:
            return
        start = self._viewport.get_effective_qpos()
        segments: list[tuple[np.ndarray, np.ndarray]] = []
        q_from = start
        for wp in self._waypoints:
            segments.append((q_from.copy(), wp.copy()))
            q_from = wp

        planner = self._combo_planner.currentText()  # type: ignore[assignment]
        worker = _PlanWorker(
            self._model,
            planner,
            segments,
            max_iter=int(self._sp_max_iter.value()),
            step=float(self._sp_step.value()),
            prm_samples=int(self._sp_prm_n.value()),
            prm_radius=float(self._sp_prm_r.value()),
            seed=42,
        )
        th = QThread()
        worker.moveToThread(th)
        th.started.connect(worker.run)
        worker.finished.connect(self._on_plan_done)
        worker.finished.connect(th.quit)
        worker.finished.connect(worker.deleteLater)
        th.finished.connect(th.deleteLater)
        th.finished.connect(self._clear_thread_ref)
        self._thread = th
        self._worker = worker
        th.start()
        self._status.setText("规划中…")

    def _clear_thread_ref(self) -> None:
        self._thread = None
        self._worker = None

    def _on_plan_done(self, payload: object) -> None:
        ok, msg, path = payload  # type: ignore[misc]
        if not ok:
            self._status.setText(msg)
            QMessageBox.warning(self, "规划失败", msg)
            return
        assert path is not None
        dense = densify_joint_path(path, steps_per_seg=12)
        self._last_planned_dense = dense
        self._viewport.set_planned_path(dense)
        can_exec = len(dense) > 0
        self._btn_exec.setEnabled(can_exec)
        self._vtk_toolbar.sync_plan_exec_enabled(plan=True, exec_=can_exec)
        self._status.setText(
            "规划成功：已显示绿色轨迹，实体未移动。点击「执行」驱动机械臂沿路径运动。"
        )

    def _start_execute_path(self) -> None:
        if self._exec_timer.isActive():
            return
        dense = self._last_planned_dense
        if not dense:
            QMessageBox.information(self, "提示", "请先点击「规划」并得到成功结果。")
            return
        if self._thread is not None:
            QMessageBox.information(self, "提示", "规划进行中，请稍候。")
            return
        self._exec_path = dense
        self._exec_idx = 0
        self._btn_plan.setEnabled(False)
        self._btn_exec.setEnabled(False)
        self._vtk_toolbar.sync_plan_exec_enabled(plan=False, exec_=False)
        self._status.setText("执行中：实体沿路径运动…")
        self._exec_timer.start(42)

    def _execute_path_step(self) -> None:
        if self._exec_path is None:
            self._stop_execute_path()
            return
        if self._exec_idx >= len(self._exec_path):
            self._stop_execute_path(finished=True)
            return
        q = self._exec_path[self._exec_idx]
        self._data.qpos[:] = q
        mujoco.mj_forward(self._model, self._data)
        self._exec_idx += 1

    def _stop_execute_path(self, finished: bool = False) -> None:
        self._exec_timer.stop()
        self._exec_path = None
        self._exec_idx = 0
        can_exec = bool(self._last_planned_dense)
        self._btn_plan.setEnabled(True)
        self._btn_exec.setEnabled(can_exec)
        self._vtk_toolbar.sync_plan_exec_enabled(plan=True, exec_=can_exec)
        if finished:
            self._viewport.clear_virtual_pose()
            self._read_joints_into_spins()
            self._read_ee_into_spins()
            self._status.setText("执行完成：实体已沿路径到达终点。")

    def closeEvent(self, e) -> None:
        self._feature_dlg.close()
        self._stop_execute_path()
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(e)
