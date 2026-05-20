from __future__ import annotations

import os

_silenced = False


def silence_vtk_output_window() -> None:
    """禁止 VTK 弹出 vtkOutputWindow（错误仍可通过日志排查）。"""
    global _silenced
    if _silenced:
        return

    try:
        from vtkmodules.vtkCommonCore import vtkOutputWindow

        class _SuppressedOutputWindow(vtkOutputWindow):
            def DisplayText(self, text: str) -> None:  # noqa: N802
                pass

            def DisplayErrorText(self, text: str) -> None:  # noqa: N802
                pass

            def DisplayWarningText(self, text: str) -> None:  # noqa: N802
                pass

            def DisplayGenericWarningText(self, text: str) -> None:  # noqa: N802
                pass

            def DisplayDebugText(self, text: str) -> None:  # noqa: N802
                pass

        vtkOutputWindow.SetInstance(_SuppressedOutputWindow())
    except Exception:
        try:
            import vtk

            vtk.vtkObject.GlobalWarningDisplayOff()
        except Exception:
            pass

    try:
        import pyvista as pv

        pv.set_error_output_file(os.devnull)
    except Exception:
        pass

    _silenced = True
