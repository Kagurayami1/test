"""Load VSensor saved camera frames for Qt display (aligned with recon_gui acquisition_tab)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImage, QPixmap


def _normalize_depth_to_u8(arr: np.ndarray) -> np.ndarray:
    if arr.size == 0:
        return arr.astype(np.uint8, copy=False)
    work = arr.astype(np.float32, copy=False)
    valid = work[np.isfinite(work) & (work > 0)]
    if valid.size == 0:
        lo, hi = float(work.min()), float(work.max())
    else:
        lo, hi = float(valid.min()), float(valid.max())
    if hi <= lo:
        hi = lo + 1.0
    scaled = (work - lo) / (hi - lo) * 255.0
    return np.clip(scaled, 0.0, 255.0).astype(np.uint8)


def _depth_png_to_qimage(path: Path) -> QImage:
    """Read 16-bit depth PNG via VTK (same stack as PyVista)."""
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy

    reader = vtk.vtkPNGReader()
    reader.SetFileName(str(path))
    reader.SetFileDimensionality(2)
    reader.Update()
    vtk_img = reader.GetOutput()
    if vtk_img is None or vtk_img.GetPointData() is None:
        raise ValueError(f"深度图无像素数据：{path}")
    scalars = vtk_to_numpy(vtk_img.GetPointData().GetScalars())
    dims = vtk_img.GetDimensions()
    w, h = int(dims[0]), int(dims[1])
    if scalars.size != w * h:
        raise ValueError(f"深度图尺寸异常：{path}")
    arr = np.asarray(scalars, dtype=np.float32).reshape((h, w))
    gray = _normalize_depth_to_u8(arr)
    out = QImage(gray.data, w, h, w, QImage.Format.Format_Grayscale8)
    return out.copy()


def qimage_from_path(path: Path) -> QImage:
    """Load BMP/PNG camera frame; depth 16-bit is scaled to 8-bit grayscale for display."""
    suffix = path.suffix.lower()
    if suffix == ".png" and "depth" in path.stem.lower():
        try:
            return _depth_png_to_qimage(path)
        except Exception:
            pass

    img = QImage(str(path))
    if img.isNull():
        raise ValueError(f"无法读取图像：{path}")

    fmt = img.format()
    if fmt == QImage.Format.Format_Grayscale16:
        w, h = img.width(), img.height()
        try:
            ptr = img.constBits()
            nbytes = w * h * 2
            if hasattr(ptr, "setsize"):
                ptr.setsize(nbytes)
            arr = np.frombuffer(ptr, dtype=np.uint16, count=w * h).reshape((h, w))
        except Exception:
            return _depth_png_to_qimage(path)
        gray = _normalize_depth_to_u8(arr)
        out = QImage(gray.data, w, h, w, QImage.Format.Format_Grayscale8)
        return out.copy()

    if fmt == QImage.Format.Format_Grayscale8:
        return img.copy()

    if img.hasAlphaChannel():
        return img.convertToFormat(QImage.Format.Format_RGB888)

    if fmt not in (
        QImage.Format.Format_RGB888,
        QImage.Format.Format_RGB32,
        QImage.Format.Format_ARGB32,
    ):
        converted = img.convertToFormat(QImage.Format.Format_RGB888)
        if converted.isNull():
            raise ValueError(f"不支持的图像格式：{path}")
        return converted.copy()
    return img.copy()


def pixmap_from_path(path: Path, *, target_size: QSize | None = None) -> QPixmap:
    img = qimage_from_path(path)
    pix = QPixmap.fromImage(img)
    if target_size is None or target_size.width() < 8 or target_size.height() < 8:
        return pix
    return pix.scaled(
        target_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
