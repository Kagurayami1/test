from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QGroupBox, QLabel, QPlainTextEdit, QVBoxLayout

from registration_app.services.registration_pipeline import RegistrationStepResult


class ResultPanel(QGroupBox):
    def __init__(self, parent=None) -> None:
        super().__init__("配准结果", parent)
        layout = QVBoxLayout(self)
        self.metrics_label = QLabel("尚未配准")
        self.matrix_text = QPlainTextEdit()
        self.matrix_text.setReadOnly(True)
        self.matrix_text.setMinimumHeight(150)
        layout.addWidget(self.metrics_label)
        layout.addWidget(self.matrix_text)
        self.set_transform(np.eye(4))

    def set_transform(self, matrix: np.ndarray) -> None:
        arr = np.asarray(matrix, dtype=float)
        lines = ["  ".join(f"{arr[r, c]: .6f}" for c in range(4)) for r in range(4)]
        self.matrix_text.setPlainText("\n".join(lines))

    def set_metrics(self, result: RegistrationStepResult) -> None:
        flip_hint = ""
        if result.rotation_trace < 0.0:
            flip_hint = "\n⚠ 旋转接近 180°，预览若看似贴合，导出到仿真可能上下颠倒。"
        if result.global_fitness < 0.35:
            flip_hint += "\n⚠ global fitness 偏低，导出前请确认预览完全重合。"
        self.metrics_label.setText(
            f"{result.method}\n"
            f"inlier: fitness={result.fitness:.4f}, rmse={result.rmse_mm:.3f} mm\n"
            f"global: fitness={result.global_fitness:.4f}, rmse={result.global_rmse_mm:.3f} mm\n"
            f"up_align={result.up_alignment:.3f}, rot_trace={result.rotation_trace:.3f}\n"
            f"time={result.duration_ms} ms"
            f"{flip_hint}"
        )
