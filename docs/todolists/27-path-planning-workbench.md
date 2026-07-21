# Todo：独立路径规划工作台

- ID：X05
- 状态：`[ ]`
- 依赖：B02、B04、C01-C03
- 旧项目：`moveit_gui/main_window.py`、`rviz_viewport.py`

交付：VTK 场景、手动关节、末端位置 IK、规划器参数、路径点、规划和执行；保持独立窗口和取消生命周期。

建议文件：独立 target、`planning/PlanningMainWindow.*`、Planning Controller/Model、专属 VTK viewport。

验收：至少一组旧模型上的 IK、规划、取消和执行轨迹与旧工具对照通过；不把该能力重新耦合到主焊接界面。
