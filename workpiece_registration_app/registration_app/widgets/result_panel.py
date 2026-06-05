from __future__ import annotations

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from registration_app.services.registration_pipeline import RegistrationStepResult


class ResultPanel(QWidget):
    coarseRequested = Signal()
    fineRequested = Signal()
    localRoiRequested = Signal()
    secondLocalRoiRequested = Signal()
    coarseMatrixSaveRequested = Signal()
    coarseMatrixLoadRequested = Signal()
    initialMatrixClearRequested = Signal()
    exportRequested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("resultPanel")
        self.setMinimumWidth(300)
        self.setMaximumWidth(380)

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
        layout.addWidget(self._build_actions())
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

    def set_status(self, message: str) -> None:
        self.status_label.setText(message)

    def set_busy(self, busy: bool) -> None:
        for button in self._buttons:
            button.setEnabled(not busy)

    def _build_actions(self) -> QFrame:
        frame = QFrame(self)
        frame.setObjectName("actionPanel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        title = QLabel("配准与输出")
        title.setObjectName("actionTitle")
        layout.addWidget(title)

        row = QHBoxLayout()
        self.btn_coarse = QPushButton("自动粗配准")
        self.btn_fine = QPushButton("精配准 ICP")
        row.addWidget(self.btn_coarse)
        row.addWidget(self.btn_fine)
        layout.addLayout(row)

        roi_row = QHBoxLayout()
        self.btn_local_roi = QPushButton("局部 ROI 精配准")
        self.btn_second_local_roi = QPushButton("二次局部精配准")
        roi_row.addWidget(self.btn_local_roi)
        roi_row.addWidget(self.btn_second_local_roi)
        layout.addLayout(roi_row)

        matrix_row = QHBoxLayout()
        self.btn_save_coarse_matrix = QPushButton("保存粗配准矩阵")
        self.btn_load_coarse_matrix = QPushButton("加载默认粗配准矩阵")
        matrix_row.addWidget(self.btn_save_coarse_matrix)
        matrix_row.addWidget(self.btn_load_coarse_matrix)
        layout.addLayout(matrix_row)

        self.btn_clear_initial_matrix = QPushButton("清空当前初值")
        self.btn_export = QPushButton("导出结果 JSON")
        self.btn_export.setObjectName("primaryActionButton")
        self.status_label = QLabel("请先连接设备并拍照采集点云。")
        self.status_label.setObjectName("actionStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.btn_clear_initial_matrix)
        layout.addWidget(self.btn_export)
        layout.addWidget(self.status_label)

        self.btn_coarse.clicked.connect(self.coarseRequested)
        self.btn_fine.clicked.connect(self.fineRequested)
        self.btn_local_roi.clicked.connect(self.localRoiRequested)
        self.btn_second_local_roi.clicked.connect(self.secondLocalRoiRequested)
        self.btn_save_coarse_matrix.clicked.connect(self.coarseMatrixSaveRequested)
        self.btn_load_coarse_matrix.clicked.connect(self.coarseMatrixLoadRequested)
        self.btn_clear_initial_matrix.clicked.connect(self.initialMatrixClearRequested)
        self.btn_export.clicked.connect(self.exportRequested)
        self._buttons = (
            self.btn_coarse,
            self.btn_fine,
            self.btn_local_roi,
            self.btn_second_local_roi,
            self.btn_save_coarse_matrix,
            self.btn_load_coarse_matrix,
            self.btn_clear_initial_matrix,
            self.btn_export,
        )
        return frame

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
            QFrame#actionPanel {
                background: #081c29;
                border: 1px solid #1d5577;
                border-radius: 6px;
            }
            QLabel#actionTitle {
                color: #e9fbff;
                font-size: 14px;
                font-weight: 800;
            }
            QLabel#actionStatus {
                color: #9fc6d7;
                background: #061018;
                border: 1px solid #132f42;
                border-radius: 5px;
                padding: 8px;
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
            QPushButton {
                color: #d9f6ff;
                background: #0b2a3e;
                border: 1px solid #246488;
                border-radius: 5px;
                padding: 8px 8px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #103a55;
                border-color: #38a3d6;
            }
            QPushButton:disabled {
                color: #557285;
                background: #08151d;
                border-color: #123043;
            }
            QPushButton#primaryActionButton {
                color: #ffffff;
                background: #0878b9;
                border-color: #25a7e4;
            }
            """
        )
