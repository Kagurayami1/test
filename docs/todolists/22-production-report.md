# Todo：生产报表页

- ID：R01-R02
- 状态：`[~]`
- 依赖：S01-S03、C07
- 旧项目：`ProductionReportPage.qml`、报表模型
- 当前草稿：`REMAKE/productionreportpage.*`

## R01 日报/月报界面

交付：日报/月报切换、柱图、环图、统计卡、当前时间和空/加载状态。

验收：图表从模型读取数值；零值、单类、双类、超范围和缩放正确；固定尺寸截图对照通过。

## R02 查询和操作

交付：页面激活或日期切换时加载数据；清空/打印遵循旧主线当前真实语义。

建议文件：`pages/report/ProductionReportPage.*`、独立图表控件、`ReportModel.*`、`ReportService.*`、`ReportController.*`。

验收：加载、空数据、失败、切换、清空确认和打印请求有测试；旧主线仍为演示时使用显式 demo 服务并显示演示标记。
