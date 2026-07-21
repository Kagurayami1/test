# Todo：工件配准流程与参数方案

- ID：X02
- 状态：`[ ]`
- 依赖：X01、C04-C05
- 旧项目：`registration_panel.py`

交付：流程 Tab、参数方案 Tab、连接设备、拍照、加载 STL、点云/STL 预处理、准备配准、方案加载/保存/恢复默认。

建议文件：`registration/RegistrationWorkflowPanel.*`、`RegistrationProfileModel.*`、页面 Controller。

验收：步骤使能顺序、后台取消、方案 JSON 兼容、非法输入和失败反馈有测试；导入内容由本面板激活/操作时加载。
