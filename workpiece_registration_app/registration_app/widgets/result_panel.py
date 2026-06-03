from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from registration_app.services.registration_pipeline import RegistrationStepResult


class ResultPanel(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("resultPanel")
        self.setMinimumWidth(260)
        self.setMaximumWidth(320)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 14, 12, 14)
        layout.setSpacing(10)

        title = QLabel("配准结果")
        title.setObjectName("resultTitle")
        self.metrics_label = QLabel("尚未配准")
        self.metrics_label.setObjectName("metricsLabel")
        self.metrics_label.setWordWrap(True)
        self.matrix_text = QPlainTextEdit()
        self.matrix_text.setObjectName("matrixText")
        self.matrix_text.setReadOnly(True)
        self.matrix_text.setMinimumHeight(170)

        layout.addWidget(title)
        layout.addWidget(self.metrics_label)
        layout.addWidget(self.matrix_text, 1)
        self.set_transform(np.eye(4))
        self._apply_style()

    def set_transform(self, matrix: np.ndarray) -> None:
        arr = np.asarray(matrix, dtype=float)
        lines = ["  ".join(f"{arr[r, c]: .6f}" for c in range(4)) for r in range(4)]
        self.matrix_text.setPlainText("\n".join(lines))

    def set_metrics(self, result: RegistrationStepResult) -> None:
        hints: list[str] = []
        if result.rotation_trace < 0.0:
            hints.append("旋转接近 180 度，导出前请确认预览方向。")
        if result.global_fitness < 0.35:
            hints.append("global fitness 偏低，请确认 STL 与点云重合。")
        hint_text = "\n".join(hints)
        if hint_text:
            hint_text = f"\n\n提示：\n{hint_text}"
        self.metrics_label.setText(
            f"方法：{result.method}\n"
            f"inlier fitness：{result.fitness:.4f}\n"
            f"inlier rmse：{result.rmse_mm:.3f} mm\n"
            f"global fitness：{result.global_fitness:.4f}\n"
            f"global rmse：{result.global_rmse_mm:.3f} mm\n"
            f"up align：{result.up_alignment:.3f}\n"
            f"rot trace：{result.rotation_trace:.3f}\n"
            f"耗时：{result.duration_ms} ms"
            f"{hint_text}"
        )

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget#resultPanel {
                background: #07131b;
                color: #d7edf7;
                border-left: 1px solid #16405c;
            }
            QLabel#resultTitle {
                color: #f4fbff;
                font-size: 18px;
                font-weight: 800;
                padding-bottom: 4px;
            }
            QLabel#metricsLabel {
                color: #b8d7e6;
                background: #081c29;
                border: 1px solid #1d5577;
                border-radius: 6px;
                padding: 10px;
                font-family: Consolas, "Microsoft YaHei UI";
            }
            QPlainTextEdit#matrixText {
                color: #eaf9ff;
                background: #03101a;
                border: 1px solid #1d5577;
                border-radius: 6px;
                padding: 10px;
                font-family: Consolas;
                font-size: 12px;
                selection-background-color: #168bd0;
            }
            """
        )
