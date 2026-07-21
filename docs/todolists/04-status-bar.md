# Todo：状态栏

- ID：S03
- 状态：`[x]`
- 依赖：S01、C06
- 旧项目：`qml/shell/StatusBar.qml`、`TelemetryBridge`、`LogModel`
- 当前实现：`REMAKE/shell/StatusBar.*`、`REMAKE/models/AppStatusModel.*`

交付：时间、日志摘要、TCP、电流电压、当前状态和版本显示。

实现结论：标题栏时钟、日志摘要和底部遥测状态统一由 `AppStatusModel` 更新。默认离线构建显示 `--` 和“未接入”，只有显式调用演示或实时更新入口后才显示数值；实时无数据、断连和恢复均保留独立状态。

验收：

- [x] 时钟和状态由模型更新。
- [x] 实时、演示和未接入状态在 UI 上明确区分。
- [x] 固定遥测值不冒充实时数据。
- [x] 断连、恢复和无数据状态有测试。
