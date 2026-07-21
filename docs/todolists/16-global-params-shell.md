# Todo：全局参数容器

- ID：G00
- 状态：`[ ]`
- 依赖：S02、C07
- 旧项目：`GlobalParamsMenu.qml`、`GlobalParamsPage.qml`
- 当前草稿：`REMAKE/globalparamspage.*`

交付：标定、焊接、系统、工件、安全五个入口及按需子页容器。

建议文件：`pages/params/GlobalParamsPage.*`、`ParamsPageRegistry.*`、`ParamModel.*`。

验收：

- [ ] 五个子页分别注册，首次进入才创建并读取参数。
- [ ] 标题、入口、切换和菜单层级与旧主线一致。
- [ ] 一个子页加载失败不阻塞其他子页。
- [ ] 容器不通过条件分支实现五套业务表单。
