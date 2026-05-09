from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class UserInfoDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowTitle("用户信息")
        self.setModal(True)
        self.setMinimumWidth(560)
        self.setObjectName("userInfoDialog")

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        title_bar = QFrame()
        title_bar.setObjectName("dialogTitleBar")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(8)
        title = QLabel("用户信息")
        title.setObjectName("sectionTitle")
        close_button = QPushButton("关闭")
        close_button.setObjectName("windowCloseButton")
        close_button.setFixedHeight(22)
        close_button.clicked.connect(self.reject)
        title_layout.addWidget(title)
        title_layout.addStretch(1)
        title_layout.addWidget(close_button)
        root.addWidget(title_bar)

        form_box = QFrame()
        form_box.setObjectName("industrialPanel")
        form = QFormLayout(form_box)
        form.setContentsMargins(12, 12, 12, 12)
        form.setSpacing(8)

        username = QLineEdit("admin")
        role = QComboBox()
        role.addItems(["管理员", "操作员", "技术员"])
        password = QLineEdit("******")
        password.setEchoMode(QLineEdit.EchoMode.Password)
        confirm = QLineEdit("******")
        confirm.setEchoMode(QLineEdit.EchoMode.Password)
        remark = QTextEdit("系统管理员账户")
        remark.setMaximumHeight(90)

        form.addRow("用户名", username)
        form.addRow("角色", role)
        form.addRow("密码", password)
        form.addRow("确认密码", confirm)
        form.addRow("备注", remark)
        root.addWidget(form_box)

        buttons = QHBoxLayout()
        for text, obj_name, slot in [
            ("添加", "ghostButton", None),
            ("修改", "ghostButton", None),
            ("删除", "dangerButton", None),
            ("保存", "primaryButton", self.accept),
        ]:
            button = QPushButton(text)
            button.setObjectName(obj_name)
            if slot is not None:
                button.clicked.connect(slot)
            buttons.addWidget(button)
        buttons.addStretch(1)
        root.addLayout(buttons)
