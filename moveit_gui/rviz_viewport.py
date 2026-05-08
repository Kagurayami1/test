"""
RViz 风格的 3D 视图（PyVista / VTK 嵌入 Qt），不依赖 ROS2。
含：光照、抗锯齿、主次地面网格、半透明地面、末端标记、路径网格缓存。
"""

from __future__ import annotations

import sys
import types

import mujoco
import numpy as np
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QMouseEvent, QShowEvent
from PySide6.QtWidgets import QSizePolicy, QWidget, QVBoxLayout

sys.modules.setdefault(
    "vtkmodules.vtkRenderingMatplotlib",
    types.ModuleType("vtkmodules.vtkRenderingMatplotlib"),
)

try:
    import pyvista as pv
    import vtk
    from pyvistaqt import QtInteractor as _BaseQtInteractor
except ImportError as e:  # pragma: no cover
    pv = None  # type: ignore
    vtk = None  # type: ignore
    _BaseQtInteractor = None  # type: ignore
    IkQtInteractor = None  # type: ignore
    _IMPORT_ERR = e
else:
    _IMPORT_ERR = None

    class IkQtInteractor(_BaseQtInteractor):
        """拖拽 IK 开启时：左键由本类处理 IK；Alt+左键交给 VTK 旋转（避免与轨迹球争用左键）。"""

        def __init__(self, ik_host: "RvizStyleViewport"):
            self._ik_host = ik_host
            super().__init__(parent=ik_host)

        def mousePressEvent(self, e: QMouseEvent) -> None:
            if self._ik_host._drag_ik and e.button() == Qt.MouseButton.LeftButton:
                if e.modifiers() & Qt.KeyboardModifier.AltModifier:
                    super().mousePressEvent(e)
                else:
                    self._ik_host._ik_drag_begin()
                    e.accept()
                return
            super().mousePressEvent(e)

        def mouseReleaseEvent(self, e: QMouseEvent) -> None:
            if self._ik_host._drag_ik and e.button() == Qt.MouseButton.LeftButton:
                if e.modifiers() & Qt.KeyboardModifier.AltModifier:
                    super().mouseReleaseEvent(e)
                else:
                    self._ik_host._ik_drag_end()
                    e.accept()
                return
            super().mouseReleaseEvent(e)

        def mouseMoveEvent(self, e: QMouseEvent) -> None:
            if self._ik_host._drag_ik and (e.buttons() & Qt.MouseButton.LeftButton):
                if e.modifiers() & Qt.KeyboardModifier.AltModifier:
                    super().mouseMoveEvent(e)
                    return
                self._ik_host._ik_drag_at_screen(int(e.position().x()), int(e.position().y()))
                e.accept()
                return
            super().mouseMoveEvent(e)

from moveit_gui import kinematics as kin


def _vtk_matrix4(m: np.ndarray) -> "vtk.vtkMatrix4x4":
    mat = vtk.vtkMatrix4x4()
    for i in range(4):
        for j in range(4):
            mat.SetElement(i, j, float(m[i, j]))
    return mat


def _set_actor_transform(actor: object, m4: np.ndarray) -> None:
    if hasattr(actor, "user_matrix"):
        try:
            actor.user_matrix = m4
            return
        except Exception:
            pass
    if hasattr(actor, "SetUserMatrix"):
        actor.SetUserMatrix(_vtk_matrix4(m4))


def _translation_matrix(t: np.ndarray) -> np.ndarray:
    m4 = np.eye(4, dtype=np.float64)
    m4[:3, 3] = t
    return m4


def _geom_template(model: mujoco.MjModel, gid: int) -> pv.PolyData | None:
    gt = int(model.geom_type[gid])
    s = np.array(model.geom_size[gid], dtype=np.float64)
    if gt == mujoco.mjtGeom.mjGEOM_BOX:
        sx, sy, sz = float(s[0]), float(s[1]), float(s[2])
        return pv.Box(bounds=[-sx, sx, -sy, sy, -sz, sz])
    if gt == mujoco.mjtGeom.mjGEOM_SPHERE:
        return pv.Sphere(radius=float(s[0]), theta_resolution=18, phi_resolution=18)
    if gt == mujoco.mjtGeom.mjGEOM_CYLINDER:
        r, hl = float(s[0]), float(s[1])
        return pv.Cylinder(
            center=(0, 0, 0), direction=(0, 0, 1), radius=r, height=max(hl * 2.0, r * 0.05), resolution=28
        )
    if gt == mujoco.mjtGeom.mjGEOM_CAPSULE:
        r, hl = float(s[0]), float(s[1])
        h = max(hl * 2.0, r * 0.1)
        return pv.Cylinder(center=(0, 0, 0), direction=(0, 0, 1), radius=r, height=h, resolution=22)
    if gt == mujoco.mjtGeom.mjGEOM_ELLIPSOID:
        sp = pv.Sphere(radius=1.0, theta_resolution=16, phi_resolution=16)
        sp.points[:, 0] *= float(s[0])
        sp.points[:, 1] *= float(s[1])
        sp.points[:, 2] *= float(s[2])
        return sp
    if gt == mujoco.mjtGeom.mjGEOM_MESH:
        mid = int(model.geom_dataid[gid])
        if mid < 0 or model.nmesh <= 0:
            return None
        try:
            vadr = int(model.mesh_vertadr[mid])
            vn = int(model.mesh_vertnum[mid])
            verts = np.array(model.mesh_vert[vadr : vadr + 3 * vn], dtype=np.float64).reshape(-1, 3)
            fadr = int(model.mesh_faceadr[mid])
            fn = int(model.mesh_facenum[mid])
            if fn <= 0 or vn <= 0:
                return None
            faces = np.array(model.mesh_face[fadr : fadr + fn], dtype=np.int64)
            fv = np.hstack([np.full((fn, 1), 3, dtype=np.int64), faces.reshape(-1, 3)]).ravel()
            mesh = pv.PolyData(verts, faces=fv)
            try:
                mesh.compute_normals(inplace=True, cell_normals=False, point_normals=True)
            except Exception:
                pass
            return mesh
        except Exception:
            return pv.Sphere(radius=0.02, theta_resolution=10, phi_resolution=10)
    return None


def _rgba(model: mujoco.MjModel, gid: int) -> tuple[float, float, float, float]:
    """几何颜色：有材质引用时用 mat_rgba（UR5e 视觉 mesh 如此），否则用 geom 自身 rgba。"""
    matid = int(model.geom_matid[gid])
    if matid >= 0:
        c = np.array(model.mat_rgba[matid], dtype=np.float64)
    else:
        c = np.array(model.geom_rgba[gid], dtype=np.float64)
    return float(c[0]), float(c[1]), float(c[2]), float(max(float(c[3]), 0.25))


def _world_ray_from_display(plotter: pv.Plotter, x: int, y_from_top: int) -> tuple[np.ndarray, np.ndarray]:
    ren = plotter.renderer
    w, h = ren.GetSize()
    if w <= 0 or h <= 0:
        return np.zeros(3), np.array([0.0, 0.0, 1.0])
    y_vtk = h - 1 - int(y_from_top)

    def _world_at(z_disp: float) -> np.ndarray:
        ren.SetDisplayPoint(float(x), float(y_vtk), z_disp)
        ren.DisplayToWorld()
        wp = ren.GetWorldPoint()
        return np.array([wp[0], wp[1], wp[2]], dtype=np.float64) / max(float(wp[3]), 1e-12)

    p0 = _world_at(0.0)
    p1 = _world_at(1.0)
    d = p1 - p0
    dn = np.linalg.norm(d)
    if dn < 1e-9:
        d = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    else:
        d /= dn
    return p0, d


def _merge_lines(lines: list[pv.PolyData]) -> pv.PolyData:
    if not lines:
        raise ValueError("empty lines")
    if len(lines) == 1:
        return lines[0]
    return pv.merge(lines)


def _set_actor_visible(actor: object, visible: bool) -> None:
    v = bool(visible)
    try:
        if hasattr(actor, "SetVisibility"):
            actor.SetVisibility(v)  # type: ignore[union-attr]
            return
    except Exception:
        pass
    inner = getattr(actor, "actor", None)
    if inner is not None:
        try:
            inner.SetVisibility(v)
            return
        except Exception:
            pass


def _geom_in_ghost_arm(model: mujoco.MjModel, g: int) -> bool:
    """与真实网格相同过滤，但排除场景障碍（幽灵臂只复制机器人本体+焊枪）。"""
    grp = int(model.geom_group[g])
    if grp == 3 or grp >= 4:
        return False
    if _geom_template(model, g) is None:
        return False
    bid = int(model.geom_bodyid[g])
    bname = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, bid) or ""
    return bname != "planning_obstacle"


# 拖拽预览：半透明虚拟臂（与 MJCF 材质色区分）
_GHOST_ARM_COLOR = (0.22, 0.92, 0.76)
_GHOST_EE_COLOR = "#d4a5ff"
_GHOST_OPACITY = 0.5


class RvizStyleViewport(QWidget):
    """VTK 场景：光照、网格、地面、机械臂网格、路径管、末端标记。"""

    configurationChanged = Signal()

    def __init__(self, model: mujoco.MjModel, data: mujoco.MjData, *, site_name: str = "attachment_site"):
        super().__init__()
        if _IMPORT_ERR is not None or pv is None or IkQtInteractor is None:
            raise ImportError(
                "RViz 风格视图需要：pip install pyvista pyvistaqt"
            ) from _IMPORT_ERR

        self.model = model
        self.data = data
        self.site_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, site_name)
        if self.site_id < 0:
            raise ValueError(f"未找到 site: {site_name}")

        self.setMinimumSize(640, 480)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._drag_ik = False
        self._data_scratch = mujoco.MjData(model)
        self._ik_dragging = False
        self._ghost_q: np.ndarray | None = None

        self._planned_path_joints: list[np.ndarray] | None = None
        self._user_waypoint_ee: list[np.ndarray] = []

        self._path_actor_green: object | None = None
        self._path_actor_yellow: object | None = None
        self._path_sig_green: bytes | None = None
        self._path_sig_yellow: bytes | None = None

        self._ee_marker_actor: object | None = None
        self._hud_corner: object | None = None

        self._float_margin = 8
        self._float_left: QWidget | None = None
        self._float_right: QWidget | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._plotter = IkQtInteractor(self)
        self._plotter.setAttribute(
            Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True
        )
        self._plotter.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._setup_render_style()
        self._add_lights()
        self._add_ground_and_grid()
        self._plotter.add_axes(line_width=3, labels_off=True, x_color="#e85555", y_color="#55cc55", z_color="#5588ff")
        layout.addWidget(self._plotter)

        self._geom_entries: list[tuple[int, object]] = []
        self._geom_ghost_entries: list[tuple[int, object]] = []
        self._ee_ghost_marker_actor: object | None = None
        self._build_robot_meshes()
        self._add_ee_marker()
        self._build_ghost_meshes()
        self._add_ghost_ee_marker()

        self._plotter.enable_trackball_style()
        self._plotter.reset_camera()
        self._plotter.camera_position = [
            (1.2, -1.2, 0.9),
            (0.0, 0.0, 0.4),
            (0.0, 0.0, 1.0),
        ]

        self._setup_entity_pose_hud()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(33)

    def set_scene_visible(self, visible: bool) -> None:
        """隐藏/显示 VTK 三维渲染区；浮动工具条与侧栏仍为视口子控件，布局不变。"""
        self._plotter.setVisible(visible)
        if visible:
            if not self._timer.isActive():
                self._timer.start(33)
            self._plotter.render()
        else:
            self._timer.stop()

    def set_floating_toolbars(
        self, left: QWidget | None, right: QWidget | None
    ) -> None:
        """将左右透明工具条作为本视口子控件叠在 VTK 之上（避免 Windows 上 OpenGL 盖住 overlay 兄弟控件）。"""
        self._float_left = left
        self._float_right = right
        if left is not None:
            left.setParent(self)
            left.show()
        if right is not None:
            right.setParent(self)
            right.show()
        self._relayout_floating_toolbars()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout_floating_toolbars()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._relayout_floating_toolbars)

    def _relayout_floating_toolbars(self) -> None:
        m = self._float_margin
        w = max(self.width(), 1)
        self._plotter.lower()
        if self._float_left is not None:
            self._float_left.adjustSize()
            self._float_left.move(m, m)
        if self._float_right is not None:
            self._float_right.adjustSize()
            tw = self._float_right.width()
            if tw <= 0:
                tw = max(self._float_right.sizeHint().width(), 1)
            self._float_right.move(max(m, w - tw - m), m)
        # 右侧功能条叠在最上层：先抬左侧，再抬右侧，并显式把左侧压在右侧之下
        if self._float_left is not None:
            self._float_left.raise_()
        if self._float_right is not None:
            self._float_right.raise_()
        if self._float_left is not None and self._float_right is not None:
            self._float_left.stackUnder(self._float_right)
            self._float_right.raise_()

    def _stack_floating_toolbars_above_plotter(self) -> None:
        if self._float_left is None and self._float_right is None:
            return
        self._plotter.lower()
        if self._float_left is not None:
            self._float_left.raise_()
        if self._float_right is not None:
            self._float_right.raise_()
        if self._float_left is not None and self._float_right is not None:
            self._float_left.stackUnder(self._float_right)
            self._float_right.raise_()

    def _setup_entity_pose_hud(self) -> None:
        """在 VTK 视图左下角叠加实体机械臂末端位姿与关节角（随 _refresh 更新）。"""
        try:
            ann = vtk.vtkCornerAnnotation()
            ann.SetMaximumFontSize(13)
            ann.SetMinimumFontSize(9)
            tp = ann.GetTextProperty()
            tp.SetColor(0.9, 0.92, 0.95)
            tp.SetBold(True)
            try:
                tp.SetFontFamilyToCourier()
            except Exception:
                pass
            ann.SetText(0, "实体机械臂\n加载中…")
            self._plotter.renderer.AddViewProp(ann)
            self._hud_corner = ann
        except Exception:
            self._hud_corner = None

    def _format_entity_pose_hud(self) -> str:
        p, quat = kin.site_pose_world(self.model, self.data, self.site_id)
        q = self.data.qpos[: self.model.nq]
        nq = int(self.model.nq)
        lines = [
            "实体机械臂",
            f"末端 xyz(m) {p[0]:.4f}  {p[1]:.4f}  {p[2]:.4f}",
            f"姿态 wxyz   {quat[0]:.4f}  {quat[1]:.4f}  {quat[2]:.4f}  {quat[3]:.4f}",
            "关节(rad)",
        ]
        if nq <= 4:
            lines.append("  " + "  ".join([f"q{i}={float(q[i]):.3f}" for i in range(nq)]))
        else:
            mid = (nq + 1) // 2
            lines.append("  " + "  ".join([f"q{i}={float(q[i]):.3f}" for i in range(mid)]))
            lines.append("  " + "  ".join([f"q{i}={float(q[i]):.3f}" for i in range(mid, nq)]))
        return "\n".join(lines)

    def _setup_render_style(self) -> None:
        self._plotter.set_background("#2b2b2b", top="#383838")
        try:
            self._plotter.enable_anti_aliasing("msaa")
        except Exception:
            try:
                self._plotter.enable_anti_aliasing()
            except Exception:
                pass
        try:
            self._plotter.enable_depth_peeling(number_of_peels=4)
        except Exception:
            pass

    def _add_lights(self) -> None:
        try:
            self._plotter.remove_all_lights()
        except Exception:
            pass
        try:
            key = pv.Light(position=(2.0, -1.5, 2.5), focal_point=(0.0, 0.0, 0.35), color="white")
            fill = pv.Light(position=(-1.8, 1.5, 1.2), focal_point=(0.0, 0.0, 0.2), color="#dde6ff", intensity=0.45)
            self._plotter.add_light(key)
            self._plotter.add_light(fill)
        except Exception:
            pass

    def _add_ground_and_grid(self) -> None:
        extent = 2.0
        z_plane = -0.002
        try:
            floor = pv.Plane(
                center=(0.0, 0.0, z_plane),
                direction=(0.0, 0.0, 1.0),
                i_size=extent * 2.0,
                j_size=extent * 2.0,
                i_resolution=1,
                j_resolution=1,
            )
            self._plotter.add_mesh(
                floor,
                color="#353535",
                opacity=0.42,
                smooth_shading=True,
                pickable=False,
                name="rviz_floor",
            )
        except Exception:
            pass

        minor: list[pv.PolyData] = []
        major: list[pv.PolyData] = []
        step_m = 0.1
        z = 0.0
        n = int(round(extent / step_m))
        for i in range(-n, n + 1):
            t = i * step_m
            a = pv.Line((t, -extent, z), (t, extent, z))
            b = pv.Line((-extent, t, z), (extent, t, z))
            if i % 5 == 0:
                major.extend([a, b])
            else:
                minor.extend([a, b])
        if minor:
            self._plotter.add_mesh(
                _merge_lines(minor),
                color="#5c5c5c",
                line_width=1,
                pickable=False,
                name="rviz_grid_minor",
            )
        if major:
            self._plotter.add_mesh(
                _merge_lines(major),
                color="#8a8a8a",
                line_width=1.5,
                pickable=False,
                name="rviz_grid_major",
            )

    def _build_robot_meshes(self) -> None:
        for g in range(self.model.ngeom):
            grp = int(self.model.geom_group[g])
            if grp == 3:
                continue
            if grp >= 4:
                continue
            tmpl = _geom_template(self.model, g)
            if tmpl is None:
                continue
            r, g0, b, a = _rgba(self.model, g)
            is_mesh = int(self.model.geom_type[g]) == mujoco.mjtGeom.mjGEOM_MESH
            actor = self._plotter.add_mesh(
                tmpl,
                color=(r, g0, b),
                opacity=float(a),
                smooth_shading=is_mesh,
                show_edges=False,
                ambient=0.22,
                diffuse=0.78,
                specular=0.25,
                specular_power=15.0,
                name=f"geom_{g}",
            )
            self._geom_entries.append((g, actor))

    def _build_ghost_meshes(self) -> None:
        gr, gg, gb = _GHOST_ARM_COLOR
        for g in range(self.model.ngeom):
            if not _geom_in_ghost_arm(self.model, g):
                continue
            tmpl = _geom_template(self.model, g)
            if tmpl is None:
                continue
            is_mesh = int(self.model.geom_type[g]) == mujoco.mjtGeom.mjGEOM_MESH
            actor = self._plotter.add_mesh(
                tmpl,
                color=(gr, gg, gb),
                opacity=_GHOST_OPACITY,
                smooth_shading=is_mesh,
                show_edges=False,
                ambient=0.38,
                diffuse=0.62,
                specular=0.12,
                specular_power=10.0,
                pickable=False,
                name=f"ghost_geom_{g}",
            )
            self._geom_ghost_entries.append((g, actor))
            _set_actor_visible(actor, False)

    def _add_ee_marker(self) -> None:
        sp = pv.Sphere(radius=0.012, theta_resolution=16, phi_resolution=16)
        try:
            sp.compute_normals(inplace=True, cell_normals=False, point_normals=True)
        except Exception:
            pass
        self._ee_marker_actor = self._plotter.add_mesh(
            sp,
            color="#ff7043",
            opacity=1.0,
            smooth_shading=True,
            ambient=0.3,
            diffuse=0.85,
            specular=0.4,
            name="ee_site_marker",
        )

    def _add_ghost_ee_marker(self) -> None:
        sp = pv.Sphere(radius=0.011, theta_resolution=14, phi_resolution=14)
        try:
            sp.compute_normals(inplace=True, cell_normals=False, point_normals=True)
        except Exception:
            pass
        self._ee_ghost_marker_actor = self._plotter.add_mesh(
            sp,
            color=_GHOST_EE_COLOR,
            opacity=min(1.0, _GHOST_OPACITY + 0.35),
            smooth_shading=True,
            ambient=0.4,
            diffuse=0.7,
            specular=0.15,
            pickable=False,
            name="ghost_ee_site_marker",
        )
        _set_actor_visible(self._ee_ghost_marker_actor, False)

    def set_drag_ik_enabled(self, on: bool) -> None:
        self._drag_ik = on
        if not on:
            self._ik_dragging = False
            self._ghost_q = None
            self._hide_ghost_visuals()

    def clear_virtual_pose(self) -> None:
        """清除虚拟臂位形（回 home / 规划完成 / 切换场景时调用，采集点回到实体 qpos）。"""
        self._ghost_q = None
        self._ik_dragging = False
        self._hide_ghost_visuals()

    def get_effective_qpos(self) -> np.ndarray:
        """勾选拖拽末端时：若已有虚拟位形则返回虚拟关节角，否则返回实体 data.qpos。"""
        nq = int(self.model.nq)
        if self._drag_ik and self._ghost_q is not None:
            g = np.asarray(self._ghost_q, dtype=np.float64).reshape(-1)
            if g.size >= nq:
                return g[:nq].copy()
        return np.array(self.data.qpos[:nq], dtype=np.float64).copy()

    def _hide_ghost_visuals(self) -> None:
        for _, actor in self._geom_ghost_entries:
            _set_actor_visible(actor, False)
        if self._ee_ghost_marker_actor is not None:
            _set_actor_visible(self._ee_ghost_marker_actor, False)

    def _ik_drag_begin(self) -> None:
        self._ik_dragging = True

    def _ik_drag_end(self) -> None:
        """松手不写入实体关节；保留 _ghost_q 供采集路径点 / 规划起点。"""
        self._ik_dragging = False

    def _ik_drag_at_screen(self, x: int, y: int) -> None:
        self._plotter.render()
        head, direction = _world_ray_from_display(self._plotter, x, y)
        nq = int(self.model.nq)

        if self._ghost_q is not None:
            self._data_scratch.qpos[:] = self.data.qpos
            self._data_scratch.qpos[:nq] = self._ghost_q[:nq]
            mujoco.mj_forward(self.model, self._data_scratch)
            ee = np.array(self._data_scratch.site_xpos[self.site_id], dtype=np.float64)
        else:
            ee = np.array(self.data.site_xpos[self.site_id], dtype=np.float64)

        dist = float(np.linalg.norm(ee - head))
        target = head + direction * max(dist, 0.25)

        if self._ghost_q is not None:
            q0 = np.array(self._ghost_q[:nq], dtype=np.float64).copy()
        else:
            q0 = np.array(self.data.qpos[:nq], dtype=np.float64)

        self._data_scratch.qpos[:] = self.data.qpos
        self._data_scratch.qpos[:nq] = q0
        q, ok = kin.ik_position(self.model, self._data_scratch, self.site_id, target, q0)
        if ok:
            self._ghost_q = np.array(q, dtype=np.float64).copy()

    def set_planned_path(self, path: list[np.ndarray] | None) -> None:
        self._planned_path_joints = path
        self._path_sig_green = None
        self._refresh()

    def set_waypoint_markers(self, ee_positions: list[np.ndarray]) -> None:
        self._user_waypoint_ee = [np.array(p, dtype=np.float64).copy() for p in ee_positions]
        self._path_sig_yellow = None
        self._refresh()

    def _ee_path_from_joints(self) -> list[np.ndarray]:
        if not self._planned_path_joints:
            return []
        pts: list[np.ndarray] = []
        for q in self._planned_path_joints:
            p = kin.fk_site(self.model, self._data_scratch, q, self.site_id)
            pts.append(p.copy())
        return pts

    @staticmethod
    def _polyline_signature(points: list[np.ndarray]) -> bytes | None:
        if len(points) < 2:
            return None
        arr = np.asarray(points, dtype=np.float64)
        rounded = np.round(arr, 5)
        return rounded.tobytes()

    def _update_path_line_cached(
        self,
        name: str,
        points: list[np.ndarray],
        color: str,
        attr_actor: str,
        attr_sig: str,
    ) -> None:
        sig = self._polyline_signature(points)
        prev_sig = getattr(self, attr_sig)
        if sig == prev_sig and getattr(self, attr_actor) is not None:
            return
        setattr(self, attr_sig, sig)

        prev_actor = getattr(self, attr_actor)
        if len(points) < 2:
            if prev_actor is not None:
                self._plotter.remove_actor(prev_actor)
                setattr(self, attr_actor, None)
            return

        if prev_actor is not None:
            self._plotter.remove_actor(prev_actor)
            setattr(self, attr_actor, None)

        poly = pv.lines_from_points(np.asarray(points, dtype=np.float64), close=False)
        try:
            tube = poly.tube(radius=0.0045, n_sides=10)
            try:
                tube.compute_normals(inplace=True, cell_normals=False, point_normals=True)
            except Exception:
                pass
        except Exception:
            tube = poly

        actor = self._plotter.add_mesh(
            tube,
            color=color,
            smooth_shading=True,
            ambient=0.25,
            diffuse=0.8,
            pickable=False,
            name=name,
        )
        setattr(self, attr_actor, actor)

    def _refresh(self) -> None:
        mujoco.mj_forward(self.model, self.data)
        for g, actor in self._geom_entries:
            R = np.array(self.data.geom_xmat[g], dtype=np.float64).reshape(3, 3)
            t = np.array(self.data.geom_xpos[g], dtype=np.float64)
            m4 = np.eye(4, dtype=np.float64)
            m4[:3, :3] = R
            m4[:3, 3] = t
            _set_actor_transform(actor, m4)

        if self._ee_marker_actor is not None:
            p = np.array(self.data.site_xpos[self.site_id], dtype=np.float64)
            _set_actor_transform(self._ee_marker_actor, _translation_matrix(p))

        show_ghost = self._drag_ik and self._ghost_q is not None
        if show_ghost:
            nq = int(self.model.nq)
            self._data_scratch.qpos[:] = self.data.qpos
            self._data_scratch.qpos[:nq] = self._ghost_q[:nq]
            mujoco.mj_forward(self.model, self._data_scratch)
            for g, actor in self._geom_ghost_entries:
                R = np.array(self._data_scratch.geom_xmat[g], dtype=np.float64).reshape(3, 3)
                t = np.array(self._data_scratch.geom_xpos[g], dtype=np.float64)
                m4 = np.eye(4, dtype=np.float64)
                m4[:3, :3] = R
                m4[:3, 3] = t
                _set_actor_transform(actor, m4)
                _set_actor_visible(actor, True)
            if self._ee_ghost_marker_actor is not None:
                pg = np.array(self._data_scratch.site_xpos[self.site_id], dtype=np.float64)
                _set_actor_transform(self._ee_ghost_marker_actor, _translation_matrix(pg))
                _set_actor_visible(self._ee_ghost_marker_actor, True)
        else:
            self._hide_ghost_visuals()

        self._update_path_line_cached(
            "path_green",
            self._ee_path_from_joints(),
            "#26d95c",
            "_path_actor_green",
            "_path_sig_green",
        )
        self._update_path_line_cached(
            "path_yellow",
            self._user_waypoint_ee,
            "#f5d742",
            "_path_actor_yellow",
            "_path_sig_yellow",
        )

        if self._hud_corner is not None:
            try:
                self._hud_corner.SetText(0, self._format_entity_pose_hud())
            except Exception:
                pass

        self._plotter.render()
        self._stack_floating_toolbars_above_plotter()

    def closeEvent(self, e) -> None:
        self._timer.stop()
        if hasattr(self, "_plotter") and self._plotter is not None:
            self._plotter.close()
        super().closeEvent(e)
