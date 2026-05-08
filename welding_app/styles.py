APP_STYLE = """
QMainWindow, QWidget {
    background: #0e1318;
    color: #dce6ef;
    font-family: "Microsoft YaHei", "Segoe UI", Arial;
    font-size: 12px;
}
QMenuBar, QMenu {
    background: #0b1015;
    color: #dce6ef;
    border: 1px solid #1d2731;
}
QMenuBar::item:selected, QMenu::item:selected {
    background: #203040;
}
QToolBar {
    background: #0b1015;
    border: 0;
    border-bottom: 1px solid #24313d;
    spacing: 6px;
    padding: 8px 10px;
}
QDockWidget {
    titlebar-close-icon: none;
    titlebar-normal-icon: none;
}
QDockWidget::title {
    background: #0b1015;
    color: #9fb4c8;
    padding: 8px 10px;
    border-bottom: 1px solid #24313d;
}
QTreeWidget, QPlainTextEdit, QTextEdit, QTableWidget, QListWidget {
    background: #111820;
    color: #dce6ef;
    border: 1px solid #263340;
    border-radius: 6px;
    selection-background-color: #264d73;
}
QTreeWidget {
    padding: 6px;
    outline: none;
}
QTreeWidget::item {
    min-height: 25px;
    border-radius: 4px;
    padding: 3px 5px;
}
QTreeWidget::item:hover {
    background: #1b2835;
}
QTreeWidget::item:selected {
    background: #154d73;
    color: #f4fbff;
}
QHeaderView::section {
    background: #16202a;
    color: #cbd5e1;
    border: 0;
    padding: 5px;
}
QGroupBox {
    border: 1px solid #2b3a48;
    border-radius: 7px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    color: #d7e3ee;
    font-weight: 600;
    background: #111820;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    color: #8ecbff;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: #0c1218;
    border: 1px solid #33475a;
    border-radius: 5px;
    color: #e5edf5;
    min-height: 28px;
    padding: 2px 8px;
}
QPushButton, QToolButton {
    background: #1d2a36;
    color: #eef4fb;
    border: 1px solid #34495c;
    border-radius: 6px;
    min-height: 30px;
    padding: 5px 12px;
}
QPushButton:hover, QToolButton:hover {
    background: #293b4c;
    border-color: #4e6b82;
}
QPushButton:pressed, QToolButton:pressed {
    background: #16232e;
}
QPushButton#primaryButton {
    background: #0f73b7;
    border-color: #1f93dc;
    font-weight: 600;
}
QPushButton#dangerButton {
    background: #85343a;
    border-color: #a6464e;
}
QSplitter::handle {
    background: #0e1318;
}
QStatusBar {
    background: #0b1015;
    color: #9fb4c8;
    border-top: 1px solid #24313d;
}
QTabWidget::pane {
    border: 1px solid #263340;
    border-radius: 7px;
    background: #101720;
    top: -1px;
}
QTabBar::tab {
    background: #111a23;
    color: #9fb4c8;
    border: 1px solid #263340;
    border-bottom: none;
    padding: 8px 14px;
    margin-right: 3px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}
QTabBar::tab:selected {
    background: #172536;
    color: #eef7ff;
}
QTabBar::tab:hover {
    background: #1b2c3d;
}
QWidget#panelShell {
    background: #0f151c;
    border: 1px solid #22303d;
    border-radius: 8px;
}
QLabel#panelTitle {
    color: #f1f7fd;
    font-size: 14px;
    font-weight: 650;
}
QWidget#heroBar {
    background: #101923;
    border: 1px solid #263746;
    border-radius: 8px;
}
QLabel#heroTitle {
    color: #f5fbff;
    font-size: 18px;
    font-weight: 700;
}
QLabel#heroSubTitle {
    color: #94a9bb;
    font-size: 12px;
}
QLabel#metricCard {
    background: #0b1219;
    border: 1px solid #253747;
    border-radius: 7px;
    color: #dce6ef;
    padding: 8px 10px;
}
QFrame#monitorCard {
    background: #0b1219;
    border: 1px solid #253747;
    border-radius: 7px;
}
QFrame#monitorCard QLabel {
    color: #9fb4c8;
}
"""
