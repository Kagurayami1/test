# Todo：工件配准结果与导出

- ID：X04
- 状态：`[ ]`
- 依赖：X02-X03、C03-C04
- 旧项目：`registration_app/widgets/result_panel.py`

交付：粗配准、ICP、局部 ROI、二次局部配准、矩阵保存/加载/清空、指标和结果 JSON 导出。

建议文件：`registration/RegistrationResultPanel.*`、`RegistrationPipelineController.*`。

验收：旧样本输出字段和变换矩阵等价；重任务在后台且可取消；失败不会留下可导出的陈旧结果。
