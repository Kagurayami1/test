# DEC-B：工件预览展示层与 GeometryViewport 解耦指导

## 1. 文档定位

本文承接 [`decoupleA.md`](decoupleA.md)。只有 DEC-A 已完成、现有工件预览已经稳定迁移到 `VtkViewportBase`，并记录构建、原生 OpenGL、截图和生命周期证据后，才开始 DEC-B。

DEC-B 只解除工件 Viewport 对 Overlay、FPS 和占位展示的具体依赖。VTK actor、点云/网格转换、相机和输入算法仍留在 `GeometryViewport`，由 DEC-C 处理。

状态：`[x]` 已于 2026-07-21 完成 B0-B3 实施与验收。

## 2. 252k 上下文边界

- 一个会话默认只实施本文最早的一个未完成阶段，不与 DEC-A 收尾或 DEC-C Scene 拆分合并。
- 开工只读 `docs/index.md`、本文、worklog 中 `DEC-B` 记录，以及第 8 节列出的页面展示代码和相关测试。
- 不读取配准、路径规划或 Simulation 图像页代码；本阶段产生的 Presenter/Overlay 默认是工件页私有实现。
- 每个阶段必须保持工件预览可运行，不能用“下一阶段会接回来”解释 Overlay、FPS、菜单或占位文本暂时缺失。

## 3. 当前事实与旧方案修正

实施前必须重新核对代码。当前右键显示菜单、详情动作和三个显示 QAction 已经位于 `WorkpiecePreviewSidebarPresenter`；因此：

- 不再新建一个重复拥有右键菜单的 `GeometryViewportPresenter`；
- `GeometryViewport::contextMenuRequested` 继续作为语义化请求，由现有 SidebarPresenter 处理；
- DEC-B 新增的组合对象只处理 Overlay、FPS、占位层和相关状态，建议命名 `WorkpieceViewportPresenter`；
- `WorkpiecePreviewSidebarPresenter` 与 `WorkpieceViewportPresenter` 互不持有，只由 Page 组合；
- 详情侧栏、文件操作和工件业务状态不进入新 Presenter。

当前需要解除的具体依赖是：

- `GeometryViewport.h` include 并公开 `GeometryViewportOverlay`；
- Viewport 构造 Overlay、记录帧、代理 FPS 查询并处理 Overlay resize/raise；
- Viewport 创建“请选择 STL 或 PCD 工件”占位 QLabel；
- Overlay 自己持有 FPS timer/采样状态，绘制与运行统计混在一起。

## 4. 目标依赖

```text
WorkpiecePreviewPage
├── WorkpiecePreviewController
├── WorkpiecePreviewSidebarPresenter  现有右键菜单和详情侧栏
├── WorkpieceViewportPresenter        Overlay、FPS、占位文本和叠层同步
│   ├── WorkpieceViewportOverlay
│   ├── FrameRateSampler
│   └── placeholder QLabel
└── GeometryViewport                  工件 VTK 场景和输入，继承 VtkViewportBase

GeometryViewport ──> VtkViewportBase + 中立视图状态
WorkpieceViewportPresenter ──> GeometryViewport 的公开信号/命令
WorkpieceViewportOverlay ──> 中立视图状态

禁止：GeometryViewport -> WorkpieceViewportOverlay / QLabel / FPS sampler
禁止：WorkpieceViewportOverlay -> GeometryViewport / VTK / Page / Controller
禁止：两个 Presenter 互相持有或共同拥有同一 QAction
```

Overlay 可以继续以 Viewport 作为 Qt parent 以保持 QWidget 叠层，但创建者和逻辑组合者必须是 Page/Presenter。Qt parent 负责唯一物理销毁；Presenter 只保存 `QPointer`，不得再次 delete。

## 5. 建议文件与职责

### 5.1 中立状态类型

将 `GeometryViewDirection`、Overlay 真正需要的相机基向量、scene/display 状态移出具体 Overlay 头文件。文件可放在 `rendering/vtk/VtkViewState.h`，但只允许放多个 VTK 页面确实具有相同含义的值对象。

工件专属的 trackball、wireframe、face-selection 状态应留在 `pages/workpiece_preview/WorkpieceViewportState.h`，不要为了未来页面预留一个不断扩张的通用状态类。

任何状态对象都不得拥有 QWidget、VTK 指针、文件路径或 timer。

### 5.2 `pages/workpiece_preview/FrameRateSampler.*`

只订阅 `frameRendered`、累计真正成功的 Render，并按当前 1 秒语义发布 FPS。页面停用时停止 timer 并恢复 `FPS: --`，重新激活后从零开始，且自身不触发渲染。

只有第二个页面出现完全相同的采样需求后，才考虑移动到 `rendering/vtk/`。当前先保持页面私有。

### 5.3 `pages/workpiece_preview/WorkpieceViewportOverlay.*`

由当前 `GeometryViewportOverlay` 迁移而来，只根据相机基向量/显示状态绘制六向坐标和 FPS，处理端点投影、深度排序、悬停/命中，并发出 `viewDirectionRequested`。

不得包含 timer、帧计数、Viewport 指针、VTK 类型、Render 调用、scene 生命周期或菜单逻辑。

### 5.4 `pages/workpiece_preview/WorkpieceViewportPresenter.*`

页面级组合对象，负责：

- 以 Viewport 为 Qt parent 创建 Overlay 和透明鼠标的占位 QLabel；
- 订阅 Viewport 的 camera、scene、frame、激活/停用和 resize 语义；
- 驱动 Overlay 状态、FPS 和占位显示；
- 将 `viewDirectionRequested` 转为 Viewport 的预设视角命令；
- 维护 raise/geometry，但不修改 VTK actor，不调用 `Render()`。

如果 Viewport 当前没有稳定的 resize/active 信号，应增加中立信号或由 Page 的 event filter 转发，不得让 Presenter 读取 Viewport 私有成员。

### 5.5 `GeometryViewport.*`

DEC-B 完成后仍负责工件场景、相机、拾取和 Qt 输入，但不再 include/创建/返回/调用具体 Overlay，不含占位 QLabel、FPS timer、帧记录或 FPS 代理。它只发布中立状态/请求；成功 Render 后只发 `frameRendered`，仍不向 Page 暴露 actor 或 renderer。

## 6. 生命周期与线程契约

- Overlay、Presenter、QLabel、QTimer、Viewport 和 VTK 对象全部属于 GUI 线程。
- Presenter 由 Page 通过 QObject parent 或明确 RAII 拥有；不要同时使用 Qt parent 和手工 delete 管理同一对象。
- Overlay 以 Viewport 为 Qt parent 时，Presenter 应使用 `QPointer`；Page shutdown 先停 Presenter 的连接/timer，再关闭 Viewport。
- 页面停用隐藏菜单/Overlay 活动态并停止 FPS，但不销毁 Overlay、Viewport、RenderWindow 或 context。
- 页面恢复只刷新状态并请求一次合并渲染，不建立重复信号连接。
- DEC-A 的单一 render scheduler、GUI 线程 `Render()`、单次 RenderWindow 解绑和 profile 分离契约继续有效。

## 7. 分阶段实施

### B0：校准展示基线

- 核对现有 SidebarPresenter 已拥有的菜单和 QAction，删除旧文档中“迁出菜单”的过时假设。
- 固定 Overlay 六向投影、负方向标签、透明命中区、FPS、占位文本和 `1440x900` 截图测试。
- 记录 Page、Viewport、Overlay、两个 Presenter 的当前对象数量和父子关系。

完成条件：只增加测试/证据，不改生产行为。

### B1：抽取状态和 FPS sampler

- 将方向和必要快照类型移出 Overlay 头文件；工件专属状态留在页面目录。
- 新建页面私有 `FrameRateSampler`，由它订阅成功帧并负责 timer。
- Overlay 改为被动接收 FPS 和相机/显示状态，移除内部 timer 与帧记录。
- 暂时允许 Viewport 继续创建 Overlay，但不再参与 FPS 统计。

完成条件：Overlay/FPS 专项测试无需 VTK 和 RenderWindow；原生页面 FPS 语义不变。

### B2：由 Page/Presenter 组合 Overlay 和占位层

- 新建 `WorkpieceViewportPresenter`，由 `WorkpiecePreviewPage` 创建。
- Presenter 创建 Overlay/占位层并连接 Viewport 公开信号；Viewport 删除具体 Overlay 指针和占位 QLabel。
- 删除 `viewportOverlay()`、`framesPerSecond()`、`framesPerSecondText()` 等跨层代理；测试改查 Presenter/Overlay 责任接口或页面可见行为。
- 保持 SidebarPresenter 继续独立处理右键菜单，不迁移、不复制 QAction。

完成条件：`GeometryViewport.h/.cpp` 不再出现具体 Overlay、QLabel、FPS sampler；截图、命中和层级不变。

### B3：移动命名并收口展示 API

- 将 Overlay 实现移动/重命名到 `pages/workpiece_preview/WorkpieceViewportOverlay.*`。
- 清理工程清单、旧 include、旧类型名和仅为测试暴露的 Viewport 代理。
- 明确 Page shutdown 顺序：Controller、SidebarPresenter、ViewportPresenter、GeometryViewport。
- 重复执行 50 次 activate/deactivate，确认对象不重建、连接不累积、FPS timer 不泄漏。

完成条件：工件展示层完全页面私有；公共 `rendering/vtk/` 不包含工件 Overlay、菜单或文案。

## 8. 本阶段读取入口

实现 DEC-B 时优先读取：

- `GeometryViewport.h/.cpp` 中 Overlay、placeholder、FPS、resize、scene/camera/frame 信号相关段落；
- `GeometryViewportOverlay.*`；
- `WorkpiecePreviewPage.*`、`WorkpiecePreviewSidebarPresenter.*` 的创建、activate/deactivate/shutdown 和菜单路径；
- `TestWorkpiecePreview.cpp` 中 Overlay、菜单、FPS、截图和 50 次切换用例；
- DEC-A 已落地的 `VtkViewportBase` 公开信号，不重新设计其生命周期。

不要在本阶段读取和迁移 polydata、actor、picker、连续面 BFS 或相机输入算法。

## 9. 验证门槛

每个生产代码阶段至少执行：

1. Debug/Release 重新 qmake 和构建；
2. 状态、FPS sampler、Overlay 和 Presenter 专项测试；
3. Debug/Release offscreen `workpiece-preview`；
4. 原生 Windows `workpiece-preview`，覆盖菜单、Overlay 命中、FPS、picker、深度、线框和选面；
5. `shell` 与 `simulation-viewport` 回归；
6. 固定 `1440x900` 截图和 50 次打开/返回；
7. 加载中停用、恢复和最终关闭，确认 timer、queued signal 与 Presenter 不访问已关闭 Viewport。

结构检查示例：

```powershell
rg -n "GeometryViewportOverlay|WorkpieceViewportOverlay|QLabel|recordRenderedFrame|framesPerSecond" REMAKE\rendering\GeometryViewport.*
rg -n "#include <vtk|Render\(|GeometryViewport \*|QTimer" REMAKE\pages\workpiece_preview\WorkpieceViewportOverlay.*
rg -n "new QMenu|new QAction" REMAKE\pages\workpiece_preview
```

最终第一组不应命中展示实现；第二组不应命中反向渲染依赖或 timer；第三组只能命中既定 SidebarPresenter 菜单所有权。

## 10. 禁止事项与完成定义

禁止：

- 新建第二套右键菜单或让两个 Presenter 相互依赖；
- 为未来页面强行复用工件 Overlay/Presenter；
- 让 Overlay、Presenter 或 FPS sampler 直接调用 Render；
- 在 `.ui` 写死 runtime scene/FPS/menu checked 状态；
- 改变 Overlay 视觉、命中范围、菜单字段、快捷键或页面布局；
- 以删除现有原生测试换取解耦通过。

只有以下条件全部满足，DEC-B 才算完成：

- Viewport 不包含、不创建、不返回、不调用具体 Overlay、占位 QLabel 或 FPS 对象；
- Overlay 在无 VTK/Viewport 测试中可独立构造，FPS 由外部被动输入；
- Page 独立组合 SidebarPresenter 和 WorkpieceViewportPresenter，二者职责无重叠；
- 停用/恢复不重建对象或连接，最终关闭顺序清晰且幂等；
- W04/W04B/W04C 当前视觉、菜单、Overlay、FPS、picker 和生命周期通过原生验证；
- index/worklog 已记录实际阶段、验证结果和遗留项；DEC-C 仍保持独立未完成。

实施结果：新增页面私有 `FrameRateSampler`、`WorkpieceViewportOverlay` 与 `WorkpieceViewportPresenter`，由 `WorkpiecePreviewPage` 独立组合展示 Presenter 和既有 SidebarPresenter；中立方向/相机快照位于 `rendering/vtk/VtkViewState.h`。`GeometryViewport` 已删除具体 Overlay、占位 `QLabel` 和 FPS 代理，只保留工件 Scene、相机、拾取、输入及中立状态发布。Debug/Release 的 offscreen、原生 Windows OpenGL、真实资源、固定截图、50 次切换、MuJoCo 共存与受限 PATH 验证均通过；DEC-C Scene/交互拆分未提前实施。
