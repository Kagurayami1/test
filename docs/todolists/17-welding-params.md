# Todo：焊接参数页

- ID：G01
- 状态：`[ ]`
- 依赖：G00、C07
- 旧项目页面 key：`global-params-welding`

交付：参数列表、编辑、恢复默认和保存动作；数据由当前参数源加载。

建议文件：`pages/params/WeldingParamsPage.*`、`WeldingParamModel.*`、页面 Controller。

验收：

- [ ] 参数不写死在 `.ui`。
- [ ] 输入校验、脏状态、默认值和保存失败有测试。
- [ ] 未接真实持久化时明确保持旧主线的进程内语义。
- [ ] 离页时对未保存修改给出与基准一致的处理。
