"""OpenGL point overlay after ``mjr_render`` (client-side arrays, no VBO).

VBO creation (``glGenBuffers``) often fails when called outside MuJoCo's active
GL frame or on older/remote GL drivers. Data is prepared on the CPU in
:meth:`upload`; :meth:`draw` is only called from ``paintGL`` after ``mjr_render``.
"""

from __future__ import annotations

import numpy as np

from welding_app.config import SIMULATION_POINT_CLOUD_DEFAULT_RGB_01

try:
    from OpenGL import GL
except ImportError:  # pragma: no cover
    GL = None  # type: ignore[misc, assignment]


class SimulationPointCloudGL:
    """Hold point cloud on CPU; draw with ``GL_POINTS`` + client vertex arrays."""

    def __init__(self) -> None:
        self._points: np.ndarray | None = None
        self._colors: np.ndarray | None = None
        self._point_size_px = 2.5

    @property
    def count(self) -> int:
        return 0 if self._points is None else int(len(self._points))

    def clear(self) -> None:
        self._points = None
        self._colors = None

    def upload(
        self,
        points_m: np.ndarray,
        colors: np.ndarray | None,
        *,
        point_size_px: float,
    ) -> int:
        """CPU-only preparation (safe to call before GL context is ready)."""
        points = np.ascontiguousarray(points_m, dtype=np.float32)
        if points.ndim != 2 or points.shape[1] != 3:
            self.clear()
            return 0

        finite = np.isfinite(points).all(axis=1)
        points = points[finite]
        color_values = None
        if colors is not None:
            color_arr = np.asarray(colors)
            if len(color_arr) == len(finite):
                color_arr = color_arr[finite]
            if len(color_arr) == len(points):
                if color_arr.dtype.kind in {"u", "i"}:
                    color_arr = color_arr.astype(np.float32) / 255.0
                color_values = np.ascontiguousarray(
                    np.clip(color_arr[:, :3], 0.0, 1.0),
                    dtype=np.float32,
                )

        self._points = points
        self._colors = color_values
        self._point_size_px = max(1.0, float(point_size_px))
        return int(len(points))

    def draw(self, *args: object, **kwargs: object) -> int:
        """Draw using the current GL state left by MuJoCo ``mjr_render``."""
        if GL is None or self._points is None or len(self._points) == 0:
            return 0
        try:
            GL.glEnable(GL.GL_DEPTH_TEST)
            GL.glEnable(GL.GL_PROGRAM_POINT_SIZE)
            GL.glPointSize(self._point_size_px)

            GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
            GL.glVertexPointer(3, GL.GL_FLOAT, 0, self._points)

            if self._colors is not None and len(self._colors) == len(self._points):
                GL.glEnableClientState(GL.GL_COLOR_ARRAY)
                GL.glColorPointer(3, GL.GL_FLOAT, 0, self._colors)
            else:
                GL.glDisableClientState(GL.GL_COLOR_ARRAY)
                r, g, b = SIMULATION_POINT_CLOUD_DEFAULT_RGB_01
                GL.glColor4f(r, g, b, 1.0)

            n = int(len(self._points))
            GL.glDrawArrays(GL.GL_POINTS, 0, n)

            GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
            GL.glDisableClientState(GL.GL_COLOR_ARRAY)
            GL.glDisable(GL.GL_PROGRAM_POINT_SIZE)
            return n
        except Exception:  # noqa: BLE001
            return 0
