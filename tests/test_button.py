#!/usr/bin/env python3
"""测试按钮功能"""

import sys
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QPushButton
from PySide6.QtCore import Signal

class DemoButton(QPushButton):
    """测试按钮"""
    button_clicked = Signal(str)
    
    def __init__(self, key, name, parent=None):
        super().__init__(name, parent)
        self.key = key
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.clicked.connect(self.on_clicked)
        
    def on_clicked(self):
        self.setChecked(True)
        self.button_clicked.emit(self.key)
        print(f"Button clicked: {self.key}")

class DemoWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Button Test")
        self.setGeometry(100, 100, 300, 200)
        
        layout = QVBoxLayout(self)
        
        self.buttons = {}
        for key in ["A", "B", "C"]:
            btn = DemoButton(key, f"Button {key}")
            btn.button_clicked.connect(self.on_button_clicked)
            layout.addWidget(btn)
            self.buttons[key] = btn
            
        # 默认选中第一个
        self.buttons["A"].setChecked(True)
        
    def on_button_clicked(self, key):
        print(f"Received signal: {key}")
        
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = DemoWindow()
    window.show()
    sys.exit(app.exec())
