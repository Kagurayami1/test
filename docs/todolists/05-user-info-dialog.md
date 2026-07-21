# Todo：用户信息对话框

- ID：S04
- 状态：`[x]`
- 依赖：S01、B00 对主线入口可达性的确认
- 旧项目：`widgets/user_info_dialog.py`、旧 QWidget 用户入口

交付：若 B00 确认该界面属于最终 1:1 范围，独立复刻用户字段、按钮、无原生标题栏和关闭行为；否则记录明确退役决策。

退役结论：最终 1:1 基线是 `main_qml.py -> QmlHybridWindow`。该主线的 `qml/shell/TitleBar.qml` 仅显示不可点击的 `appBridge.userLabel`，`qml_app.py` 没有用户对话框入口；`widgets/user_info_dialog.py` 只由旧 QWidget 兼容窗口调用。按事实来源优先级，不把兼容入口功能新增到最终主线，因此不创建 `dialogs/UserInfoDialog.*`。

验收：

- [x] 有明确的退役结论。
- [x] 保留条件不成立，不创建依赖页面私有控件的对话框。
- [x] 壳层测试确认用户文本保持无对话框入口，重复点击不产生顶层对话框或残留对象。
