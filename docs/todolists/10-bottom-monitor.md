# Todo：任务页底部监控

- ID：E05
- 状态：`[x]`
- 依赖：E01、C06
- 旧项目：`qml/panels/BottomMonitorPanel.qml`、`LogModel`
- 当前草稿：`bottomMonitorPanel`

交付：运行日志、报警信息、IO 状态三个 Tab 及独立模型。

建议文件：`pages/task/monitor/BottomMonitorPanel.*`、`LogModel.*`、`AlarmModel.*`、`IoStateModel.*`。

验收：

- [x] 固定 DI/DO 灯改为模型数据。
- [x] 日志支持时间、级别、容量上限和跨线程安全追加。
- [x] 页面不可见时停止无意义刷新。
- [x] 空数据、断连、恢复和高频日志有测试且 UI 不阻塞。
- [x] 小窗压缩右侧 IO 概览时，8 路 DI 和 8 路 DO 均完整显示，不裁切末路状态。
