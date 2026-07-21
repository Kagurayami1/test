# DEC-D：多 VTK 消费者扩展前的初始化、测试与接口收口

## 1. 文档定位

本文承接已完成的 [`decoupleA.md`](decoupleA.md)、[`decoupleB.md`](decoupleB.md) 和 [`decoupleC.md`](decoupleC.md)。DEC-A/B/C 已完成工件预览迁移；DEC-D 只清理审查中发现的扩展阻力，不实现新页面、不改视觉、不改工件业务，也不改现有 MuJoCo 仿真行为。

状态：`[ ]` 未开始。默认依次实施 D1-D3，每个阶段必须可单独构建、运行、验证和回退。

## 2. 当前事实与术语边界

- `GeometryViewport` 是当前唯一已经落地的 `VtkViewportBase` 页面消费者。
- `SimulationViewport` 是任务执行页“镜像”Tab 的现有 MuJoCo/OpenGL 视口，不继承 `VtkViewportBase`，也不拥有 `VtkPointCloudLayer`。
- 任务执行页未来“图像”Tab 的 VTK 视口尚未实现、类名未定；它将是一个新的独立消费者，而不是 `SimulationViewport` 的 VTK 化。
- 未来独立点云重建页也尚未实现、类名未定；它不是任务执行页“图像”Tab，可按实际流程独占多份 PointCloudLayer。
- 三类页面只允许共享无页面语义的类代码和纯 CPU 数据；不得共享 renderer、RenderWindow、actor、mapper、polydata、layer 实例、Interactor 或页面 Controller。

本文不再用任何推测类名描述现有事实。后续 Todo 只有在实际创建类型时才确定类名和页面 API。

## 3. 本次收口的四个问题

| 审查项 | 当前事实 | DEC-D 处理 |
| --- | --- | --- |
| 1. VTK 模块初始化仍在工件文件 | 三个 `VTK_MODULE_INIT` 位于 `GeometryViewport.cpp` | D1 移入公共底座实现单元 |
| 2. Viewport 暴露跨层诊断代理 | `sceneDiagnostics()`、`interactionState()` 暴露内部结构 | D3 在测试迁移后收窄 |
| 3. 测试上下文过度集中 | `TestWorkpiecePreview.cpp` 约 65 KB、1432 行，混有底座、Layer、Scene、交互、Presenter、Controller 和原生页面回归 | D2 按所有者拆分并保留兼容 suite |
| 4. 文档把推测类名写得像现有类型 | DEC-A/C 曾使用两个未来类名 | 本次规划已纠正；D3 验收时复查全部架构文档 |

依赖顺序固定为：

```text
D1 公共 VTK 模块初始化
  -> D2 测试按职责拆分
       -> D3 Viewport 接口与文档收口
```

D3 不能先于 D2：必须先让 Scene/Interaction 的内部断言落到其直接所有者测试，再删除 Viewport 的诊断转发，避免为了让旧测试继续通过而保留错误边界。

## 4. D1：公共 VTK 模块初始化归位

### 范围

- 将 `<vtkAutoInit.h>` 和 `vtkRenderingOpenGL2`、`vtkRenderingFreeType`、`vtkInteractionStyle` 的 `VTK_MODULE_INIT` 从工件私有 `GeometryViewport.cpp` 移到 `VtkViewportBase.cpp`。
- 当前 qmake + 静态 `newvisi_core` 链路下，不新建一个仅含静态初始化、但可能因无引用而被链接器丢弃的孤立 `.cpp`；初始化与每个 VTK QWidget 都必经的 Base 实现放在同一翻译单元。
- 不把宏复制到每个页面，不修改 `rendering/vtk.pri` 的 SDK 链接/DLL 部署职责，不合并 MuJoCo compatibility profile 与 VTK core profile。

### 验收

- 生产代码中的 `VTK_MODULE_INIT` 只位于 `rendering/vtk/VtkViewportBase.cpp`，工件目录不再负责公共 VTK backend 注册。
- 直接构造 `VtkViewportBase` 的最小测试和现有 `GeometryViewport` 原生渲染均可工作，证明初始化不依赖工件类被链接或实例化。
- Debug/Release 构建、offscreen 与原生 Windows `workpiece-preview`、原生 `simulation-viewport`、受限 PATH 启动均通过。

## 5. D2：测试按真实所有者拆分

### 目标结构

建议按职责拆成以下入口；实施时可微调文件名，但不得重新合并成单个“大而全”测试类：

```text
tests/
├── TestVtkRuntime.cpp                    scheduler、Base、线程与 shutdown
├── TestVtkPointCloudLayer.cpp            公共点云层
├── TestWorkpieceRendering.cpp            Scene、Interaction、GeometryViewport
├── TestWorkpieceViewportPresentation.cpp Overlay、Presenter、菜单组合
├── TestWorkpiecePreview.cpp              Controller、Page、真实资源与原生集成
└── support/WorkpiecePreviewTestSupport.*  仅放确有复用的夹具/数据构造器
```

### 迁移规则

- 测试跟随生产所有者：Base/Layer 不包含工件 Page，Scene/Interaction 不经过 Viewport 代理断言内部 actor，页面集成测试只验证公开行为、信号、视觉和生命周期。
- `tests.pro` 和 `TestMain.cpp` 增加窄 suite，如 `vtk-runtime`、`vtk-point-cloud-layer`、`workpiece-rendering`、`workpiece-presentation`。
- 保留 `NEWVISI_TEST_SUITE=workpiece-preview` 的兼容语义：它应顺序运行所有工件预览相关窄 suite，而不只运行最后一个文件；默认全量入口不得重复执行这些 suite。
- support 目录不产生新的生产测试钩子，不保存全局 VTK 对象，不跨测试共享 QApplication、renderer 或 RenderWindow 实例。
- 只做机械迁移时不得顺带改变测试断言、skip 条件、真实资源路径解析或原生/offscreen 覆盖范围。

### 验收

- 原 `TestWorkpiecePreview.cpp` 不再包含 `VtkRenderScheduler`、`VtkViewportBase`、`VtkPointCloudLayer` 的专项测试，也不直接承担 Scene/Interaction 单元测试。
- 每个窄 suite 可单独运行；兼容 `workpiece-preview` 的通过/失败/跳过总集合与拆分前一致。
- Debug/Release 下分别运行全部新 suite；原生 VTK 测试仍覆盖真实 STL/PCD、picker、深度、截图、相机和 50 次页面切换。

## 6. D3：收窄 Viewport 诊断接口并完成文档收口

### 接口边界

- 从 `GeometryViewport` 的 public API 删除聚合转发 `sceneDiagnostics()` 和 `interactionState()`；不得换名后继续暴露同一内部结构。
- Scene 的 actor/selection/wireframe 内部断言直接针对 `WorkpieceGeometryScene`；Interaction 状态机断言直接针对 `WorkpieceInteractionController`。
- `GeometryViewport` 继续保留页面真正需要的语义命令、信号和稳定查询，例如场景类型、焊缝状态、选面数量、相机状态；本阶段不借机重命名该类或重做 API。
- `WorkpieceGeometryScene::diagnostics()` 与 `VtkPointCloudLayer::diagnostics()` 可作为各自直接测试/诊断入口保留，但它们不是跨页面契约，Page、Presenter、Controller 不得依赖其结构体。
- 不引入仅在测试宏下改变生产类布局的条件编译分支，也不通过 `friend` 把页面私有成员重新暴露给集成测试。

### 文档收口

- 复查 `decoupleA.md` 至 `decoupleD.md`，统一使用“现有 MuJoCo 镜像”“未来任务图像 Tab”“未来独立点云重建页”三种描述。
- 架构文档不得再出现把未落地类名写成现有类型的文字；后续代码真正建立类型后，再由对应 Todo 更新事实。
- DEC-C 的完成事实不得因 D3 改写；DEC-D 只记录后续测试/API 收口及其验证证据。

### 验收

- `GeometryViewport.h` 不再暴露 Scene/Interaction diagnostics 类型，页面与 Presenter 不包含或调用这些内部诊断接口。
- 页面集成测试仍覆盖用户可见行为，Scene/Interaction 专项直接覆盖内部状态；不得因删除代理而减少原有回归范围。
- DEC-D 状态、index 和 worklog 与实际验证一致；未运行的原生或截图验证不得标成完成。

## 7. 线程、生命周期与非范围

以下 DEC-A/C 契约保持不变：

- VTK/Qt GL 对象创建、actor/renderer/camera 修改、`Render()` 和最终解绑只在 GUI 线程。
- worker 只返回 `MeshData`、`PointCloudData` 等纯 CPU 值；迟到结果由页面 Controller 的 generation/shutdown 状态拒绝。
- Scene/Layer 先 detach/清场，Base 最后且仅一次 `setRenderWindow(nullptr)`；不得手工 `Finalize()` 后再解绑。
- 页面停用只暂停渲染和临时状态，不销毁或 reparent VTK QWidget；最终关闭保持幂等。

本 Todo 不包含：任务执行页 Tab 改造、默认 PCD 加载、点云重建算法/页面、VTK 视口类改名、工件视觉或交互变化、MuJoCo 重构、Mesh/Weld 通用层抽取。

## 8. 分阶段读取入口与验证门槛

- D1 只读 Base、GeometryViewport 文件头、`core.pro`/`vtk.pri` 和 Base/原生渲染测试。
- D2 只读 `tests.pro`、`TestMain.cpp`、当前 `TestWorkpiecePreview.cpp`，按测试函数所属生产类逐组迁移；不重读生产实现细节，除非断言归属无法判断。
- D3 只读 GeometryViewport/Scene/Interaction 头文件和 D2 后的对应测试，再检查四份 decouple 文档。

每个代码阶段至少执行：Debug/Release 重新 qmake 与完整构建；相关窄 suite；兼容 `workpiece-preview`；`shell`；offscreen 与原生 Windows VTK；原生 `simulation-viewport`；受限 PATH 启动。D3 另执行结构搜索和固定 `1440x900`/50 次生命周期回归，确认接口收窄没有弱化视觉与资源释放验证。

只有 D1-D3 全部完成、所有验证证据写入 worklog、index 改为 `[x]`，DEC-D 才算完成。完成后，未来任务“图像”Tab 可以只依赖公共 Base/Layer 开始自己的 Todo，而无需链接工件 Scene、Interaction、Presenter 或测试夹具。
