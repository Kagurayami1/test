from __future__ import annotations

import numpy as np

try:
    from OpenGL import GL
except ImportError:  # pragma: no cover
    GL = None  # type: ignore[misc, assignment]


class SimulationLineOverlayGL:
    """Draw 3D polylines after MuJoCo renders the scene.

    The line vertices are already in MuJoCo world meters. Drawing after
    ``mjr_render`` with depth testing disabled keeps weld seams visible even when
    they lie exactly on the STL surface.
    """

    def __init__(self) -> None:
        self._vertices: np.ndarray | None = None
        self._line_width_px = 4.0
        self._rgba = (1.0, 0.72, 0.05, 1.0)

    @property
    def count(self) -> int:
        return 0 if self._vertices is None else int(len(self._vertices) // 2)

    def clear(self) -> None:
        self._vertices = None

    def upload(
        self,
        lines_m: list[np.ndarray],
        *,
        line_width_px: float = 4.0,
        rgba: tuple[float, float, float, float] = (1.0, 0.72, 0.05, 1.0),
    ) -> int:
        segments: list[np.ndarray] = []
        for line in lines_m:
            points = np.asarray(line, dtype=np.float32)
            if points.ndim != 2 or points.shape[1] != 3:
                continue
            points = points[np.isfinite(points).all(axis=1)]
            if len(points) < 2:
                continue
            for start, end in zip(points[:-1], points[1:]):
                if np.linalg.norm(end - start) > 1e-7:
                    segments.append(np.asarray([start, end], dtype=np.float32))

        if not segments:
            self.clear()
            return 0

        self._vertices = np.ascontiguousarray(np.vstack(segments), dtype=np.float32)
        self._line_width_px = max(1.0, float(line_width_px))
        self._rgba = tuple(float(v) for v in rgba)
        return self.count

    def draw(self) -> int:
        if GL is None or self._vertices is None or len(self._vertices) == 0:
            return 0
        try:
            was_depth = bool(GL.glIsEnabled(GL.GL_DEPTH_TEST))
            GL.glDisable(GL.GL_DEPTH_TEST)
            GL.glLineWidth(self._line_width_px)
            GL.glColor4f(*self._rgba)
            GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
            GL.glVertexPointer(3, GL.GL_FLOAT, 0, self._vertices)
            GL.glDrawArrays(GL.GL_LINES, 0, int(len(self._vertices)))
            GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
            if was_depth:
                GL.glEnable(GL.GL_DEPTH_TEST)
            return self.count
        except Exception:  # noqa: BLE001
            return 0
