# Todo：任务页仿真视口

- ID：E03
- 状态：`[x]`
- 依赖：E01、C02
- 旧项目：`SimulationView`、`SimulationBridge`、MuJoCo 混合视口
- 当前草稿：`simulationViewportHost`

交付：C++ MuJoCo/OpenGL 视口，支持模型加载、复位、暂停/继续、通用轨迹预览、关节目标和相机同步。

建议文件：`rendering/SimulationViewport.*`、`rendering/MuJoCoScene.*`、`pages/task/SimulationController.*`、`SimulationModelListModel.*`。

验收：

- [x] 模型从配置/资产目录枚举，不写死在 ComboBox。
- [x] 大模型加载可取消，失败后可恢复。
- [x] 不把通用轨迹预览描述成已移除的焊接轨迹规划。
- [x] 真实 Windows OpenGL 反复切页无黑屏、双窗或上下文泄漏。

实现与验证：

- `SimulationViewport` 持久安装在 `simulationViewportHost`；页面停用只停止计时器和重绘，不换父对象、不重建视口。
- 模型由 qrc 清单和可配置资产根目录提供，经 `SimulationModelListModel` 暴露；加载在后台执行，取消或后发请求会阻止旧结果发布，失败时保留上一个可用场景并显示错误。
- 复位使用模型 keyframe 0，并执行 `mj_forward`；关节目标同步 `qpos/qvel/ctrl`，通用轨迹只作为仿真预览。
- Qt 6.11.1 / MinGW 13.1 Debug、Release 编译通过且无警告；Release offscreen 专项测试为 8 passed、0 failed、1 skipped，原生 Windows OpenGL 专项测试为 9 passed、0 failed、0 skipped。
- 原生 Release `1440x900` 截图确认真实模型完整居中、没有额外顶层窗口；测试覆盖 50 次页面激活/停用后视口实例和 OpenGL context 不变，并用 Windows DLL 文件锁确认连续换模/关闭后旧 runtime 已释放。

运行配置：资产根目录通过 `NEWVISI_SIMULATION_ASSET_ROOT`（或 `NEWVISI_LEGACY_ROOT`）提供，MuJoCo 动态库通过应用目录中的 `mujoco.dll` 或 `NEWVISI_MUJOCO_LIBRARY` 提供；缺失时视口明确显示未接入/加载失败，不伪造在线状态。
