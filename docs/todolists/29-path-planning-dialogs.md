# Todo：路径规划特征与帮助对话框

- ID：X07
- 状态：`[ ]`
- 依赖：X05
- 旧项目：`moveit_gui/main_window.py` 中 `_feature_dlg` 及帮助内容

交付：把特征/帮助界面拆为独立 Dialog，复刻标题、内容、按钮和非模态/模态行为。

建议文件：`planning/PlanningFeatureDialog.*`、必要时独立 `PlanningHelpDialog.*`。

验收：每个实际对话框均有独立类和打开/关闭测试；重复使用不累积状态或重复信号连接。
