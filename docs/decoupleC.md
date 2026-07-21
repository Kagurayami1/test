# DEC-C：工件 VTK Scene、交互与可复用点云层解耦指导

## 1. 文档定位

本文承接 [`decoupleA.md`](decoupleA.md) 和 [`decoupleB.md`](decoupleB.md)。只有公共 `VtkViewportBase` 已稳定承载现有工件视口、展示层已离开 `GeometryViewport`，并且两阶段的原生回归证据完整后，才开始 DEC-C。

DEC-C 的目标是把工件专属 Scene、连续面算法和交互状态从 QWidget 中拆出，同时只提取一个不含工件语义、可由后续页面独立实例化的公共 `VtkPointCloudLayer`。它不实现任务执行页的“图像”Tab 或独立点云重建页，也不创建跨页面共享的 Scene。

状态：`[x]` 已于 2026-07-21 完成 C0-C4 实施与验收。

## 2. 252k 上下文边界

- 一个会话默认只实施本文最早的一个未完成阶段；C0-C4 不应在同一上下文一次完成。
- 开工只读 `docs/index.md`、本文、worklog 中 `DEC-C` 记录，以及当前子阶段在第 9 节对应的代码入口。
- 不读取未来页面实现。未来页面只通过本文的依赖图约束命名和所有权，不为其预写 source/target/result 业务 API。
- 每迁移一类算法或 actor 都必须恢复构建和工件页原生运行，再进入下一类；禁止一次搬空 1500 行 Viewport 后统一修错。

## 3. 目标依赖

```text
rendering/vtk/
├── VtkViewportBase                 DEC-A，公共运行底座
├── VtkRenderScheduler              DEC-A，公共渲染调度
└── layers/VtkPointCloudLayer       唯一本阶段新增的公共场景层

pages/workpiece_preview/rendering/
├── GeometryViewport                工件 QWidget 适配器，类名暂不强制改
├── WorkpieceGeometryScene          工件 actor、picker、bounds 与 diagnostics
├── WorkpieceInteractionController  工件键鼠/相机/选择命令
└── ContinuousSurfaceSelector       纯 MeshData 算法

GeometryViewport
├── VtkViewportBase
├── WorkpieceGeometryScene -> 自己的 VtkPointCloudLayer + 工件 actor
└── WorkpieceInteractionController -> ContinuousSurfaceSelector

禁止：VtkPointCloudLayer -> WorkpieceGeometryScene / Page / Controller / 文件路径
禁止：未来 Viewport -> WorkpieceGeometryScene / WorkpieceInteractionController
禁止：任意页面共享 actor、mapper、polydata、renderer 或 RenderWindow 实例
```

未来任务执行页“图像”Tab 中的 VTK 视口应拥有自己的 PointCloudLayer；未来独立点云重建页可按实际重建流程拥有 source/target/result 等多份自己的 layer。两者当前均未实现、也未确定类名。它们与现有工件预览只共享类代码和纯数据模型，不共享活的 VTK 对象或页面 Controller；现有 MuJoCo `SimulationViewport` 不使用 PointCloudLayer。

## 4. 建议文件与职责

### 4.1 `rendering/vtk/layers/VtkPointCloudLayer.*`

只负责一份 `PointCloudData` 的 VTK 表达：独占 `vtkPolyData`、mapper、actor；更新已解析坐标/可选颜色；attach/detach 调用方 renderer；提供有限 diagnostics；保持当前无颜色点云颜色和点大小。

它不负责 PCD 路径/解析/加载状态、renderer/RenderWindow/context、相机/页面/Overlay/Render、配准角色或跨页面 VTK 缓存。

头文件应尽量通过前置声明/PIMPL 隔离 VTK 细节，避免页面 Controller 因使用 `PointCloudData` 被迫包含大量 VTK 头文件。

### 4.2 `pages/workpiece_preview/rendering/WorkpieceGeometryScene.*`

这是工件预览专属 Scene，而不是通用 `VtkGeometryScene`。它借用 Base 的 renderer，组合 PointCloudLayer 与工件 mesh/weld/wireframe/trackball/selection actor，管理 picker/bounds/清场/diagnostics，并返回由 Viewport 解释和调度的场景变化结果。

不负责 QWidget 事件、RenderWindow、surface format、context、文件 IO、Page/Presenter 或直接 `Render()`。

### 4.3 `ContinuousSurfaceSelector.*`

纯 CPU 算法，只依赖 `MeshData`，覆盖共享边 BFS、当前 35° 阈值、稳定排序、断开组件、非法 seed、退化面和空输入。

VTK picker 只负责得到 seed cell；连续面扩散不得依赖 QWidget、renderer、VTK context 或鼠标坐标。

### 4.4 `WorkpieceInteractionController.*`

只负责工件预览已有的 rotate/pan/zoom/preset/reset、快捷键、点击/拖动阈值、picker 命令和屏幕步进，并从真实 `vtkCamera` 生成对外状态，避免镜像字段成为第二套事实源。

Qt 事件仍由 Viewport 接收并立即转换为中立命令。Controller 不依赖具体 QWidget、Page、Overlay、菜单或后台任务。

### 4.5 `GeometryViewport.*`

DEC-C 完成后只作为工件页 QWidget 适配器：继承 Base、转发 Qt 输入、持有 Workpiece Scene/InteractionController、发布语义信号并请求合并渲染；最终先清 Scene，再调用基类 shutdown。

它不再包含 polydata 构建、actor 容器、连续面 BFS、大段相机算法或面向具体 actor 的公共探针。为降低一次迁移风险，本阶段不强制把类名改成 `WorkpieceGeometryViewport`；是否机械改名应另立小 Todo，不与功能迁移合并。

## 5. 数据、线程与资源规则

- `GeometryService`/未来重建服务在工作线程只产生 `MeshData`、`PointCloudData` 或其他纯 CPU 结果。
- `VtkPointCloudLayer::setData()`、Scene actor 更新、picker、camera、renderer 访问和 Render 全部在 GUI 线程。
- 迟到加载结果由 Controller generation/shutdown 状态过滤；Scene 和 layer 不处理任务取消。
- Scene/Layer 必须先从 renderer detach，再释放自身 smart pointer；RenderWindow 最后由 `VtkViewportBase` 单次解绑。
- 页面停用只禁止渲染并清理临时选择，不销毁 Scene/Layer；页面最终关闭才按 Page -> Scene -> Base 顺序释放。
- 每个 Viewport 创建自己的 Layer 实例。即使展示同一 `PointCloudData`，也各自构建 VTK 表达，以最坏兼容条件避免 context/renderer 资源共享。

Controller 只依赖 `setMesh/setPointCloud/clearScene`、焊缝命令和语义信号，不依赖 Layer、Scene、renderer 或 diagnostics。`PointCloudData` 可跨页面共享；工件 Scene/Interaction/display state 不可跨页面共享。

## 6. 分阶段实施

### C0：抽取纯连续面算法

- 将 `continuousSurfaceSelection()` 迁入 `ContinuousSurfaceSelector.*`。
- 保持当前阈值、共享边 BFS、排序和异常输入语义。
- 将算法测试从 QWidget/OpenGL 集成测试拆成纯单元测试；真实 picker 集成继续验证相同 seed/结果。

完成条件：算法测试无需 QApplication、QWidget、VTK 或 OpenGL；工件真实选面不变。

### C1：提取并迁移 `VtkPointCloudLayer`

- 先固定当前 PCD 点大小、颜色、bounds、清理和坐标行为。
- 新建 layer 并只迁移点云 polydata/mapper/actor 路径；Mesh、weld 和其他 actor 暂不动。
- 工件 `GeometryViewport`/临时 Scene 使用自己的 layer 实例；所有更新仍经现有 requestRender。
- 增加无页面的 layer 数据/diagnostics 测试和真实 PCD 页面回归。

完成条件：工件 PCD 正常迁移，layer 不包含文件 IO、Render 或页面依赖。

### C2：抽取 `WorkpieceGeometryScene`

- 按 geometry mesh -> weld -> trackball -> wireframe -> selection -> picker 的顺序逐类迁移。
- 每迁移一类 actor 立即构建并运行对应专项和原生页面测试。
- actor count、wireframe line count、opacity 等探针迁入 Scene diagnostics；删除 Viewport 的跨层代理。
- Scene 只借用 renderer，不拥有 RenderWindow，不直接 Render。

完成条件：Viewport 不再保存具体 actor/polydata 容器；STL/PCD/焊缝/选面共享同一 renderer 和深度缓冲。

### C3：抽取交互并收口 API

- 迁移拖动模式、相机操作、预设视角、reset、键盘命令和 picker 协调。
- 真实 `vtkCamera` 成为唯一事实源；删除可独立漂移的镜像字段。
- 将测试改为 Scene diagnostics、Interaction state 或页面公开行为，删除错误层级的 actor 代理。
- 复核 Page/Controller/Scene/Base 最终关闭顺序和重复 shutdown。

完成条件：键鼠混用、多圈旋转、Space reset、六向预设、`-Z` 屏幕方向、方向键缩放、picker 和 50 次切换全部通过。

### C4：机械移动工件 Viewport

- 在功能迁移已经通过后，再把 `GeometryViewport.*` 移到 `pages/workpiece_preview/rendering/`，更新 `.ui` custom widget header、工程清单和 include；暂不改类名。
- 本阶段禁止顺带修改 API、视觉或逻辑；如需改名为 `WorkpieceGeometryViewport`，另立更小 Todo。

完成条件：旧路径无生产引用，工件页与全套回归结果和 C3 一致。

## 7. 分阶段读取入口

- C0：只读 `continuousSurfaceSelection`、MeshData 定义及其测试。
- C1：只读 `setPointCloud`、点云分支的 `replaceGeometryActor`、clear/bounds、`GeometryService::loadPcd` 数据契约及 PCD 测试。
- C2：按正在迁移的 actor 方法逐段读取 `GeometryViewport.cpp`，不要同时加载相机/输入实现；读取对应原生测试。
- C3：只读 Qt 事件、相机发布、picker 协调、reset/preset 和相关测试，以及已落地 Scene API。
- C4：只读 `.ui` custom widget、工程清单、include 引用和 shell/preview 构造测试，不重读场景算法。

每个子阶段还需读取 DEC-A 的 Base 公开契约和 DEC-B 的 Presenter 信号边界，但不重新打开并改写其全部实现。

## 8. 验证门槛

每个生产代码阶段至少执行：

1. Debug/Release 重新 qmake 和构建；
2. 当前新增专项测试：`TestContinuousSurfaceSelector`、`TestVtkPointCloudLayer`、`TestWorkpieceGeometryScene` 或 `TestWorkpieceInteractionController`；
3. Debug/Release offscreen `workpiece-preview`；
4. 原生 Windows `workpiece-preview`，覆盖 STL、PCD、picker、深度、焊缝、线框、选面、相机、Overlay 和 FPS；
5. `shell` 与 `simulation-viewport` 回归，确认两种 OpenGL profile 共存；
6. 受限 PATH 启动并加载真实 STL/PCD；
7. 固定 `1440x900` 截图、50 次打开/返回、连续换工件和加载中退出。

结构检查示例：

```powershell
rg -n "vtkActor|vtkPolyData|vtkCellPicker|continuousSurfaceSelection" REMAKE\rendering\GeometryViewport.* REMAKE\pages\workpiece_preview
rg -n "QWidget|QMenu|Overlay|Render\(|QString.*path|GeometryService" REMAKE\rendering\vtk\layers\VtkPointCloudLayer.*
rg -n "WorkpieceGeometryScene|WorkpieceInteractionController" REMAKE\pages REMAKE\rendering -g "*.h" -g "*.cpp"
```

最终公共 layer 不得命中 UI、IO 或 Render；未来页面目录不得命中工件 Scene/Interaction 类型。`TestWorkpiecePreview` 保留真实页面组合、OpenGL、picker、截图、STL/PCD、焊缝和生命周期集成验证。

## 9. 禁止事项与完成定义

禁止：

- 建立三个页面共用的 `VtkGeometryScene`、Controller 或活 VTK 对象仓库；
- 过早抽取 Mesh/Weld/Selection 通用层，除非已有第二个真实消费者和相同语义；
- 让 Scene/Layer 绕过 Base scheduler 调用 Render；
- 把 PCD 文件 IO、重建算法或页面加载状态放入 `VtkPointCloudLayer`；
- 借重构改变坐标对齐、焊缝 sidecar、点大小/颜色、线框算法、选面阈值或视觉；
- 将类改名、目录大搬迁和功能迁移一次混做。

只有以下条件全部满足，DEC-C 才算完成：

- 公共 VTK 目录只保留运行底座、scheduler 和职责单一的 PointCloudLayer；
- 工件 Scene、交互、连续面算法位于工件边界，未来页面无需依赖它们；
- 每个页面独占 VTK 运行对象，工作线程只传递纯 CPU 数据；
- GeometryViewport 只做 Qt/工件语义适配，不再保存具体 actor、polydata 或算法实现；
- 工件 STL/PCD、焊缝、picker、选面、线框、Overlay、FPS、截图和生命周期全部通过原生验证；
- index/worklog 已记录每个实际子阶段、验证结果和遗留项；未来两个页面仍由各自 Todo 独立实施。

实施结果：连续面共享边 BFS 已迁入纯 `ContinuousSurfaceSelector`；公共 `VtkPointCloudLayer` 独占一份点云的 polydata、mapper 和 actor；工件 mesh、焊缝、轨迹球、线框、选面 actor、picker 与 diagnostics 已收口到 `WorkpieceGeometryScene`；相机、键鼠、预设视角、屏幕步进与 picker/连续面协调已收口到 `WorkpieceInteractionController`。`GeometryViewport` 已机械移动到 `pages/workpiece_preview/rendering/`，只保留 Qt 事件适配、工件语义信号和合并渲染请求。Debug/Release 的纯算法、offscreen、原生 Windows OpenGL、shell、MuJoCo 共存、受限 PATH、固定截图与 50 次生命周期验证均通过；未来任务执行页的“图像”Tab 和独立点云重建页均未提前实现。
