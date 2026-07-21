# Todo：焊缝任务侧栏

- ID：E02
- 状态：`[x]`
- 依赖：E01、C01、C06
- 旧项目：`qml/panels/WeldTaskSidebar.qml`、`TaskExecutionBridge`
- 当前实现：`REMAKE/pages/task_execution/WeldTaskSidebar.*`、`WeldTaskModel.*`、`WeldTaskController.*`、`REMAKE/services/WeldTaskService.*`

交付：工件/焊缝组、任务表、工艺号、当前行、全选和选择进度。

显式演示夹具位于 `REMAKE/resources/demo/weld_tasks.json`；真实工件导入使用工件 weld sidecar，不在视图或构造函数中生成任务。

验收：

- [x] 在 .ui 中放置并配置 QTableView 的静态布局和外观；任务行、勾选状态、工艺号及进度等运行数据由 QAbstractTableModel 动态提供。
- [x] 移除视图和构造函数中固定的 `WELD-CELL-09`、焊缝组和任务数量；旧基线值仅存在于显式演示夹具中，并在界面标记“演示”。
- [x] 页面首次激活或导入工件后由服务加载任务，刷新保持当前数据来源。
- [x] 选择计数和进度基于模型实际 `rowCount()`。
- [x] 空、1 条、8 条及任意数量的全选和工艺修改有测试。
- [x] 复选框在选择列内居中；按钮以模型是否全部选中为准，在“全选任务”和“全部取消”之间切换，文案、勾选、计数及进度同步更新。
