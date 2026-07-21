# Todo：工件配准点云/网格视口

- ID：X03
- 状态：`[ ]`
- 依赖：X01、C03
- 旧项目：`registration_app/widgets/point_cloud_view.py`

交付：独立 VTK 视口，显示原始点云、处理后点云、STL 采样和配准结果。

建议文件：`registration/RegistrationViewport.*`、专属 render controller。

验收：数据层切换、相机操作、反复任务和退出清理稳定；不复用主应用工件预览的控件实例或渲染上下文。
