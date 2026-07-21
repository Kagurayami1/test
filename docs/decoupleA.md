# DEC-A：共享 VTK 运行底座与工件预览迁移指导

## 1. 文档定位

本文是当前 VTK 解耦的第一份代码指导。目标是从现有 `GeometryViewport` 中抽取仅与 Qt/VTK 运行时有关的公共底座，并让工件预览成为第一个迁移消费者，同时保持 W04/W04B/W04C 的现有视觉、交互、数据和持久生命周期不变。

本文不是“新增三个页面共用的业务 Viewport”，也不实施 Simulation View 的“图像”页和后续点云重建页。`REMAKE/rendering/vtk.pri` 继续只负责 VTK SDK 链接和 DLL 部署；公共 C++ 能力放入 `rendering/vtk/` 下的小类中。

状态：`[x]` 已于 2026-07-21 完成 A0-A3 实施与验收。

## 2. 252k 上下文边界

- 一个会话默认只实施本文最早的一个未完成阶段；除非用户明确要求合并，不得同时实施 DEC-B 或 DEC-C。
- 开工时只读 `docs/index.md`、本文、worklog 中 `DEC-A` 记录，以及第 9 节列出的代码和测试入口。
- 不为本阶段读取或实现配准、路径规划、Simulation 图像页；它们只用于约束公共底座不得含有工件语义。
- 每个阶段结束都必须可构建、可运行、可单独回退；不允许留下“做完下一阶段才能恢复工件预览”的中间状态。

## 3. 当前基线与已知耦合

实施前必须重新核对代码；截至本文更新时，当前事实是：

- `GeometryViewport` 直接继承 `QVTKOpenGLNativeWidget`，同时持有 RenderWindow、renderer、`GeometryRenderScheduler`、场景 actor、输入状态、Overlay 和占位文本；
- `WorkpiecePreviewController::shutdown()` 会关闭其借用的 Viewport，最终关闭所有权仍混在 Controller 中；
- 右键菜单已经由 `WorkpiecePreviewSidebarPresenter` 组合，不应按旧方案重复新建菜单 Presenter；
- `TestWorkpiecePreview.cpp` 已覆盖 RenderWindow/context identity、原生 picker、深度、FPS、截图以及 50 次打开/返回；
- `OpenGlSurfaceFormat::applicationDefault()` 是 MuJoCo compatibility profile，而 `GeometryViewport` 单独请求 VTK core profile。

DEC-A 只迁移运行底座和最终关闭所有权。Overlay、占位文本、场景 actor、相机和输入仍暂留 `GeometryViewport`，由 DEC-B/DEC-C 后续拆分。

## 4. 目标依赖

```text
WorkpiecePreviewPage
├── WorkpiecePreviewController        异步文件加载和焊缝业务
├── WorkpiecePreviewSidebarPresenter  现有菜单和详情侧栏
└── GeometryViewport                  工件预览专属适配器，类名和 .ui 暂不变
    ├── VtkViewportBase               公共 Qt/VTK 运行底座
    │   ├── VtkRenderScheduler
    │   ├── vtkGenericOpenGLRenderWindow
    │   └── vtkRenderer
    └── 现有工件场景、输入、Overlay 和占位文本

禁止：VtkViewportBase -> WorkpiecePreviewPage / GeometryViewportOverlay
禁止：VtkViewportBase -> MeshData / PointCloudData / WeldSeam / 文件路径
禁止：任意两个页面共享 RenderWindow、renderer、interactor 或 actor
```

未来任务执行页“图像”Tab 中的独立 VTK 视口，以及未来独立点云重建页中的 VTK 视口，可以分别继承同一个 `VtkViewportBase`；它们的实际类名由各自 Todo 决定，每个实例必须独占自己的 VTK 对象。共享的是类代码，不是运行资源。现有 `SimulationViewport` 是“镜像”Tab 的 MuJoCo 视口，不属于这组 VTK 消费者。

## 5. 建议文件与职责

### 5.1 `rendering/vtk/VtkRenderScheduler.*`

由现有 `GeometryRenderScheduler` 泛化而来，只负责把请求排到其 QObject 所属线程、合并同一事件循环的重复请求，并在 `stop()` 后拒绝新请求和已排队回调。它只发出 `renderDue()`，不接触 QWidget、VTK 或业务数据。

它必须有独立测试覆盖同线程合并、跨线程排队、停止后无回调和析构前残留队列。不要为兼容同时保留两套 scheduler。

### 5.2 `rendering/vtk/VtkViewportBase.*`

继续继承 `QVTKOpenGLNativeWidget`，仅负责：

- 为本控件设置 `QVTKOpenGLNativeWidget::defaultFormat()`，保留当前 depth、stencil、MSAA 和 update behavior；
- 创建并独占一个 `vtkGenericOpenGLRenderWindow` 和一个 `vtkRenderer`；
- 提供受保护的 renderer/render-window 访问入口供派生 Viewport 组合场景；
- 统一 `requestRender()`、`setRenderingEnabled()`、show/hide 延迟渲染和成功帧计数；
- 记录 context generation，并发布 context 创建/释放与 `frameRendered` 信号；
- 提供幂等、仅 GUI 线程执行的最终 `shutdown()`。

不得包含 STL/PCD 解析和几何业务类型、actor/picker/相机/Overlay、页面/Controller/后台任务，也不为未来页面预留 source/target/result 等业务槽位。

### 5.3 `GeometryViewport.*`

迁移后仍是工件预览的公开 Viewport，并保持当前 `.ui` custom widget 类名、页面 API 和输入目标不变。它继承 `VtkViewportBase`，继续持有现有场景、Overlay、占位文本、相机和输入逻辑，但不得再自行创建第二个 RenderWindow、renderer 或 scheduler。

现有 `renderSurfaceIdentity()`、`renderWindowIdentity()`、`contextGeneration()`、`renderedFrameCount()`、`usesVtkRenderWindow()` 等公共契约应由基类继承或稳定转发。不能仅为减少改动而保留两份计数和两套 shutdown 状态。

## 6. 官方生命周期契约

实现必须以本机 VTK 9.3 头文件和 Qt 6.11 文档为准：

- `QVTKOpenGLNativeWidget` 只与 `vtkGenericOpenGLRenderWindow` 组合；不要换成平台特定 RenderWindow。
- VTK 文档明确说明：为已有窗口调用 `setRenderWindow(...)` 会 Finalize 旧窗口并释放其 OpenGL 资源。因此最终解绑只调用一次 `setRenderWindow(nullptr)`；禁止先手工 `Finalize()` 再解绑造成双重清理。
- `QOpenGLContext::aboutToBeDestroyed` 可能在控件生命周期中发生。自有 OpenGL 资源清理要在合法 context 下 `makeCurrent()`/`doneCurrent()`；不要把 context 重建误判为页面永久 shutdown。
- `Render()`、renderer/actor 修改、RenderWindow 绑定与销毁全部在 GUI 线程。后台线程只允许解析文件或计算纯 CPU 数据，并通过 queued 回调将值对象交回 GUI 线程。
- 页面切换不得 reparent Viewport。Qt 文档指出 reparent 到其他顶层窗口会更换 context/FBO；本项目保持持久 `QStackedWidget` 链路。

参考：

- [VTK `QVTKOpenGLNativeWidget`](https://vtk.org/doc/nightly/html/classQVTKOpenGLNativeWidget.html)
- [Qt 6 `QOpenGLWidget`](https://doc.qt.io/qt-6/qopenglwidget.html)
- [Qt 6 `QObject` thread affinity](https://doc.qt.io/qt-6/qobject.html#thread-affinity)
- 本机契约：`build-vtk-install/include/vtk-9.3/QVTKOpenGLNativeWidget.h`

## 7. 所有权与关闭顺序

稳定所有权必须是：

```text
WorkpiecePreviewPage
  1. 标记页面 shutdown，拒绝新页面动作
  2. Controller 取消并等待/隔离后台加载结果
  3. Presenter 停止菜单、浮层和采样活动
  4. GeometryViewport 清除派生场景资源
  5. VtkViewportBase 停止 scheduler 并解绑 RenderWindow
  6. Qt 父子对象正常析构
```

- `WorkpiecePreviewController::shutdown()` 不得关闭借用的 Viewport；它只取消任务并阻止迟到结果发布。
- 页面停用只执行取消当前加载、清除临时选择、`setRenderingEnabled(false)`；不得 Finalize、解绑或重建 RenderWindow。
- `GeometryViewport::shutdown()` 可负责“清场景后调用基类 shutdown”的适配顺序，但必须幂等；基类析构只作为兜底，不能依赖基类析构去清理派生成员。
- queued 完成回调即使已投递，也必须通过页面/Controller generation 和 shutdown 状态拒绝访问已关闭 Viewport。

## 8. 分阶段实施

### A0：冻结迁移基线

- 不改生产结构，运行并记录现有 `workpiece-preview`、`shell`、`simulation-viewport` 基线。
- 补足缺失的 scheduler 合并、双重 shutdown、RenderWindow/context identity 和迟到加载结果测试。
- 保存固定 `1440x900` 工件预览截图与当前原生 VTK 证据。

完成条件：只有测试/证据变化，页面行为不变。

### A1：泛化 scheduler

- 新建 `VtkRenderScheduler.*` 并迁移现有合并逻辑；先用专项测试固定线程和停止语义。
- 让 `GeometryViewport` 使用新 scheduler，删除 `GeometryRenderScheduler.*` 和工程清单残留。
- 仍由 `GeometryViewport::renderNow()` 执行实际 `Render()`，不提前迁移其他职责。

完成条件：仅 scheduler 责任发生移动，原生帧计数和页面交互不变。

### A2：抽取底座并迁移工件 Viewport

- 新建 `VtkViewportBase.*`，迁移 surface format、RenderWindow、renderer、scheduler、context、show/hide、render gate、帧计数和基础 shutdown。
- `GeometryViewport` 改为继承底座并使用受保护 renderer；移除自身重复运行状态。
- 保持 `GeometryViewport` 类名、`.ui` custom widget、鼠标事件接收对象和所有工件 API 不变。

完成条件：工件页真实 STL/PCD、焊缝、picker、Overlay、线框、选面和截图均无差异；Viewport/RenderWindow/context identity 在 50 次切换中不变。

### A3：收口最终关闭所有权

- Controller shutdown 只取消任务和屏蔽迟到结果。
- Page shutdown 明确依次关闭 Controller、Presenter、派生 Viewport 和底座。
- 删除手工 `Finalize()+setRenderWindow(nullptr)` 双重路径，只保留一次官方解绑路径。
- 验证重复 `shutdown()`、未 show 即退出、加载中退出、context 已失效时退出。

完成条件：应用退出无悬空任务、跨线程 QWidget/VTK 调用、重复 Finalize 或 RenderWindow 泄漏。

## 9. 本阶段读取入口

实现 DEC-A 时优先读取 `REMAKE/rendering/GeometryViewport.h`，以及 `GeometryViewport.cpp` 的构造、`requestRender`、`setRenderingEnabled`、`shutdown`、`initializeGL`、context cleanup、show/hide 和 `renderNow`；此外只读取：

- `GeometryRenderScheduler.*`、`OpenGlSurfaceFormat.*`、`rendering/vtk.pri`；
- `WorkpiecePreviewPage` 与 `WorkpiecePreviewController` 的 activate/deactivate/shutdown/load-finished 路径；
- `TestWorkpiecePreview.cpp` 中 scheduler、加载、50 次切换、原生 OpenGL 和退出相关用例；
- `TestSimulationViewport.cpp` 的 surface format 与持久 context 回归。

不要在本阶段读取和改写 GeometryViewport 的全部 actor/相机算法，除非编译错误直接要求。

## 10. 验证门槛

每个生产代码阶段至少执行：

1. Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake 和构建；
2. scheduler/底座专项测试；
3. Debug/Release offscreen `workpiece-preview`；
4. Debug/Release 原生 Windows `workpiece-preview`，覆盖 STL、PCD、picker、深度、Overlay、FPS、线框和选面；
5. `shell` 与 `simulation-viewport` 回归，确认 MuJoCo compatibility 与 VTK core profile 仍可共存；
6. 受限 PATH 启动，确认 `vtk.pri` 的 DLL 部署仍有效；
7. 固定 `1440x900` 截图、50 次打开/返回，以及加载中关闭/重复 shutdown。

结构检查示例：

```powershell
rg -n "GeometryRenderScheduler|vtkGenericOpenGLRenderWindow|vtkRenderer|Finalize\(" REMAKE\rendering REMAKE\pages\workpiece_preview
rg -n "setRenderWindow|requestRender|renderNow|aboutToBeDestroyed" REMAKE\rendering\vtk REMAKE\rendering\GeometryViewport.*
```

最终只能由底座拥有 RenderWindow、renderer、scheduler 和实际 Render 入口；生产代码不应残留手工 `Finalize()` 与解绑的双重路径。

## 11. 禁止事项与完成定义

禁止：

- 创建同时封装 MuJoCo 和 VTK 的 `Abstract3DViewport`；
- 把 VTK core profile 设为应用全局默认；
- 共享活的 VTK 对象、切页换父对象或在停用时销毁 Viewport；
- 把工件 Overlay、焊缝、选面或文件路径放入公共底座；
- 借迁移重做视觉、输入、坐标、线框或焊缝语义；
- 为通过测试删除、跳过或弱化原生 OpenGL 用例。

只有以下条件全部满足，DEC-A 才算完成：

- `VtkViewportBase` 和 `VtkRenderScheduler` 只包含公共运行职责；
- 现有工件 `GeometryViewport` 已真实继承并使用底座，不存在第二套 RenderWindow/renderer/scheduler；
- Controller 不再销毁借用 Viewport，Page 拥有最终关闭顺序；
- 单次解绑、GUI 线程渲染、context cleanup 和幂等 shutdown 有自动化与原生证据；
- 工件预览 W04/W04B/W04C 当前行为和视觉全部正常迁移；
- index/worklog 已记录实际阶段、验证结果和遗留项；DEC-B/DEC-C 尚未实施的内容保持未完成。

实施结果：`VtkViewportBase`/`VtkRenderScheduler` 已成为唯一 VTK 运行底座，`GeometryViewport` 已迁移为首个真实消费者；Controller 只取消加载，Page 按 Controller、Presenter、Viewport 顺序最终关闭。Debug/Release 的 offscreen、原生 OpenGL、真实资源、50 次切换、MuJoCo 共存、固定截图和受限 PATH 验证均通过；DEC-B/DEC-C 范围未提前实施。
