# Todo：障碍物管理对话框

- ID：X10
- 状态：`[ ]`
- 依赖：X09、用户确认保留旧独立仿真
- 旧项目：`ObstacleManagerDialog`

交付：形状、位置、尺寸、添加、预设、列表、删除、清空和关闭行为的独立 Dialog。

建议文件：`legacy/ObstacleManagerDialog.*`、独立障碍物 Model/Service。

验收：字段校验、预设、增删清空、重复打开和场景同步有测试；Dialog 不直接持有底层 MuJoCo 全局状态。
