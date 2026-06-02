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
        self.metrics_label.setText(
            f"{result.method}: fitness={result.fitness:.4f}, "
            f"rmse={result.rmse_mm:.4f} mm, time={result.duration_ms} ms"
        )
