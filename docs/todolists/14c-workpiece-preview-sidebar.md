# Todo：工件预览窗口工件管理侧栏

- ID：W04C
- 状态：`[~]`
- 依赖：W01-W03、W04-W05、W04B
- 页面：工件持久大预览 `WorkpiecePreviewPage`
- 来源：`REMAKE/pages/workpiece_manager/WorkpieceManagerPage.ui` 中的 `workpieceDetailPanel`，以及 `WorkpieceManagerPage::updateDetails()`、重命名/删除对话流程
- 当前实现：已完成共享详情栏、预览页 Presenter、页面无关操作服务和菜单组合；管理页通过工具栏“详情”显式展开侧栏，选择/双击不再隐式展开，侧栏文字由共享组件统一为白色；受限 PATH、固定 1440x900 截图及带真实旧项目资源的页面捕获仍待补齐

## 目标

将截图中工件管理页右侧的“工件详情”侧栏完整复用到工件预览窗口，并通过现有右键菜单的“显示选项”二级菜单控制显隐。这里的“侧栏”特指右侧 `workpieceDetailPanel`，不包含工件管理页左侧的分类树、文件列表，也不包含中间卡片网格、搜索、导入和刷新工具栏。

预览窗口打开某个工件后，二级菜单增加一个可勾选的“工件详情侧栏”项。勾选时显示与管理页相同尺寸、字段、状态槽位和操作语义的侧栏；取消勾选时收起侧栏，VTK 视口恢复可用空间。默认关闭，以保持 W04/W04B 当前全视口画面不变；默认值不是把状态写入 `.ui`，也不要求本 Todo 引入持久化设置。

本 Todo 交付的是页面组合、共享详情视图和工件操作边界，不是把 `WorkpieceManagerPage` 嵌入预览页，也不是让 `GeometryViewport` 了解管理页控件。

## 必须完整移植的功能

启用侧栏后，以下内容必须与工件管理页右侧详情栏保持一致：

- 标题区显示当前工件名，并保留关闭详情按钮；关闭按钮等价于取消二级菜单中的侧栏勾选。
- 预览区域保留 STL 缩略图的实际缓存图；没有缩略图、缩略图失败或 PCD 时使用现有明确的占位状态，不伪造实时渲染截图。
- 详情字段保留工件名称、完整文件路径、格式/分类/大小、修改时间和关联焊缝文件/焊缝数量。长路径可换行、可复制或通过 tooltip 查看完整值，不能被固定宽度静默截断。
- 保留“重命名”和“删除”按钮、确认对话框、忙碌禁用、非法输入/只读/同名/文件不存在等失败反馈，以及 `WorkpieceCommandController` 当前已经覆盖的 sidecar 和缩略图缓存同步语义。
- 保留“大窗口预览”按钮槽位。预览页已经是大窗口时，该动作必须是幂等的当前页呈现/聚焦请求，不得再次创建页面、重建 `GeometryViewport` 或复制 `RenderWindow`；按钮可以保持原文案，并通过禁用状态或 tooltip 明确“当前已在大窗口预览”。
- 当前路径、重命名后的新路径、sidecar 状态、缩略图和操作忙碌状态必须由同一份运行时状态驱动，不能由页面构造函数写死演示值。

## W04C-1 二级菜单与侧栏布局

- 在 W04B 已有的右键菜单中复用“显示选项”二级菜单，增加一个独立的 checkable action：`工件详情侧栏`。它只改变侧栏 QWidget 的显隐，不改变轨迹球、线框、选面、相机、焊缝或页面路由状态。
- 菜单 action 的 checked 状态、侧栏的 visible 状态和关闭按钮状态必须双向一致；重复打开菜单不能累积 `QMenu`、侧栏或信号连接。
- 侧栏应作为 `WorkpiecePreviewPage` 的布局兄弟或固定 host 子项，与 `GeometryViewport` 并列。不得把 QWidget 侧栏塞进 `QVTKOpenGLNativeWidget`、VTK renderer、Overlay 浮层或 RenderWindow；侧栏显示/隐藏时不能更换 VTK parent、surface、context 或 RenderWindow identity。
- 侧栏宽度、颜色、间距、字体、按钮顺序和信息层级以管理页 `workpieceDetailPanel` 的现状为基线。预览页尺寸不足时应按明确的最小宽度和可见区域规则处理，并给出可见的布局结果，不能让 VTK 或详情字段互相覆盖。
- 无当前工件时可以打开侧栏，但显示“未选择工件”空状态，重命名、删除和大窗口预览动作不可用；不能显示上一个工件的残留信息或 actor。

## W04C-2 共享视图、数据和操作边界

建议先抽取可复用的 `WorkpieceDetailsSidebar`（可带独立 `.ui` 源文件）以及中立的详情状态对象。管理页和预览页都组合这个视图，不互相持有页面指针。

- 详情视图只负责固定布局、字段展示、按钮意图和显隐状态；文件路径、格式标签、缩略图、焊缝统计和忙碌状态由 `WorkpieceDetailsState`/对应 Presenter 推送。
- 目录查询和详情组装进入共享的 catalog/details service 或现有 `WorkpieceDataService` 的明确接口；不要从预览页读取 `WorkpieceManagerPage` 的私有 `ui`、`selectedEntry()` 或 `WorkpieceManagerController` 内部模型。
- 重命名、删除、sidecar 同步和缩略图缓存迁移进入页面无关的 `WorkpieceOperationsService`（或等价的 services 层对象）。现有 `WorkpieceCommandController` 应改为调用该服务或作为管理页适配层；不得在预览侧栏复制一套文件操作实现。
- 重命名和删除对话框应抽为 `dialogs/` 下可复用的组件，或抽为不依赖页面的命令/确认接口；不能复制两个只改 objectName 的槽函数版本。
- 预览页只提供当前路径、显示侧栏意图和操作结果；它不扫描整个目录、不解析 JSON、不直接操作厂家 SDK，也不直接创建 VTK actor。
- 操作完成后通过共享的 catalog invalidation/change signal 通知工件管理页刷新。预览页不得反向调用管理页的刷新私有函数；返回管理页时由路由/页面注册层按现有生命周期重新激活和刷新。
- 删除当前工件成功时，必须先取消未完成加载、清空 VTK 场景和详情状态，再发出返回管理页或显示明确空状态的语义化结果；任何情况下不能继续渲染已删除路径。

推荐依赖方向：

```text
WorkpieceManagerPage ──> WorkpieceDetailsSidebar
WorkpiecePreviewPage ──> WorkpieceDetailsSidebar + WorkpiecePreviewSidebarPresenter
两者 ──> WorkpieceDetailsState / WorkpieceCatalogDetailsProvider
两者 ──> WorkpieceOperationsService
WorkpiecePreviewPage ──> WorkpiecePreviewSidebarPresenter ──> GeometryViewport 语义化菜单请求

禁止：WorkpiecePreviewPage ──> WorkpieceManagerPage
禁止：WorkpieceDetailsSidebar ──> GeometryViewport / VTK
禁止：GeometryViewport ──> WorkpieceDetailsSidebar / WorkpieceManagerController
```

当前右键菜单和显示 QAction 已由 `WorkpiecePreviewSidebarPresenter` 组合，不再以“菜单仍在 GeometryViewport”为前置假设。后续 [`decoupleA.md`](../decoupleA.md) 先迁移公共 VTK 运行底座，[`decoupleB.md`](../decoupleB.md) 再拆 Overlay/FPS/占位展示；这些架构整理不得把详情侧栏、文件操作或业务字段重新塞回 Viewport，也不阻塞 W04C 剩余截图和受限 PATH 验收。

## W04C-3 状态与交互验收

- 从管理页打开工件预览后，当前工件详情自动绑定到同一绝对路径；加载中、成功、失败、切换工件和返回页面时，侧栏状态与 VTK 当前场景同步。
- 侧栏隐藏时，视口可以完整接收鼠标拖动、滚轮、右键菜单、选面和键盘相机输入；侧栏显示时，只拦截侧栏自身控件区域，不改变视口剩余区域的命中行为。
- 重命名成功后，侧栏名称、路径、修改时间、sidecar 名称、当前页标题和 Controller 当前路径一致；旧路径不再作为后续操作目标，缩略图缓存按 W03 规则迁移或失效。
- 删除成功后不保留详情文本、缩略图、选面高亮、焊缝 actor 或渲染任务；失败时保留当前有效状态并显示明确原因。
- 取消菜单勾选、点击关闭详情、页面停用和应用关闭都必须幂等；重新激活后不会产生重复面板、重复菜单 action、重复任务或重复渲染。
- 工件路径不存在、无 sidecar、空 sidecar、非法 sidecar、PCD 和缩略图失败等状态必须沿用现有离线/占位语义，不伪造“可用”“在线”或生产状态。

## 建议文件与测试

- `REMAKE/widgets/workpiece/WorkpieceDetailsSidebar.*`：共享详情栏的固定布局、按钮意图和显示状态；静态内容可放独立 `.ui`，动态字段不得写入 `.ui`。
- `REMAKE/pages/workpiece_preview/WorkpiecePreviewSidebarPresenter.*`：将当前预览路径、详情状态、菜单 action、操作结果和侧栏生命周期组合起来，不直接创建/修改 VTK actor。
- `REMAKE/models/WorkpieceData.h` 或等价中立模型：补充共享的详情状态/变更通知所需值对象。
- `REMAKE/services/WorkpieceOperationsService.*`：承接管理页与预览页共用的重命名、删除、sidecar 和缩略图缓存操作。
- `REMAKE/dialogs/WorkpieceRenameDialog.*`、`WorkpieceDeleteDialog.*`：复用确认和输入校验流程；如现有对话框已能无页面依赖复用，则不重复新建。
- `REMAKE/pages/workpiece_manager/WorkpieceManagerPage.*`：改为组合共享详情栏并保持现有管理页视觉/行为回归，不把预览页作为操作后端。
- `REMAKE/pages/workpiece_preview/WorkpiecePreviewPage.*`：只负责 host/layout、Presenter 生命周期、路由结果和状态显示。
- `REMAKE/rendering/GeometryViewport.*`：只提供语义化菜单请求/渲染状态信号；不得新增详情业务依赖。
- `REMAKE/tests/TestWorkpieceManager.cpp`、`TestWorkpiecePreview.cpp` 及新增共享组件/服务测试：覆盖状态同步、操作失败、重复激活和生命周期。

## 验收清单

- [ ] 固定 `1440x900` 下，侧栏显示/隐藏与现有二级菜单 checked 状态一致，侧栏尺寸、字段、按钮顺序、颜色、字体和边距与管理页右侧详情栏对照通过。
- [ ] 侧栏完整显示当前工件名称、缩略图/占位图、完整路径、格式/分类/大小、修改时间、sidecar 文件和焊缝数量；无选择时无旧数据残留。
- [ ] 重命名、删除、确认/取消、非法输入、只读、同名、sidecar 和缩略图缓存行为与 W03 一致；预览页操作不会调用或嵌入管理页。
- [ ] “大窗口预览”在当前预览页上幂等，不创建第二个页面、Viewport 或 RenderWindow；删除当前工件后不会继续显示已删除文件。
- [ ] 侧栏显示/隐藏、关闭、菜单重复打开、切换工件、返回、重新激活和关闭应用均无悬空 QWidget、重复连接、重复扫描或重复渲染。
- [ ] Debug/Release 完成 qmake 配置和编译；offscreen 覆盖详情状态、菜单状态、操作结果和无上下文逻辑；真实 Windows OpenGL 覆盖原生 VTK 与侧栏合成层级、鼠标命中、深度遮挡和页面生命周期。
- [ ] 工件管理、工件预览、shell、simulation-viewport 回归通过；受限 PATH 下应用启动仍不依赖 VTK SDK 外部 PATH；至少完成 50 次预览打开/返回循环。
- [ ] 结构检查确认 `GeometryViewport` 不包含管理页/详情侧栏依赖，预览页不包含管理页私有 UI/模型访问，文件 IO 和 JSON 解析仍位于 services/controller 边界。

## 非范围与安全边界

- 不迁移工件管理页左侧分类树、文件列表、搜索、导入、新增分类和刷新目录；如需在预览窗口浏览整个工件目录，另立 Todo。
- 不重做 W04 的 VTK RenderWindow、STL/PCD 解析、焊缝加载、坐标对齐、深度遮挡或持久页面生命周期。
- 不改变 W04B 的轨迹球、线框、选面、键盘相机、六向观察控件和 FPS 语义；“工件详情侧栏”只是额外的页面级显示开关。
- 不把详情字段、菜单 checked 状态、操作结果或实时数据写死进 `.ui`；不发送机器人、焊机、相机、IO 或其他硬件命令。

## 当前阶段验证记录

已完成 Qt 6.11.1 + MinGW 13.1 Debug/Release qmake 与构建；管理页 7 个测试函数、预览页 18 个测试函数在 Debug/Release offscreen 下均无失败；Release 原生 Windows OpenGL 预览专项 18 个测试函数无失败（2 项因未设置 `NEWVISI_LEGACY_ROOT` 跳过），并覆盖现有 50 次持久预览循环。预览测试覆盖详情 action 默认关闭、显示/隐藏同步、页面级菜单组合及现有视口行为。完整验收仍需补充受限 PATH 启动和固定 1440x900 截图/真实旧项目资源捕获后再改为 `[x]`。

2026-07-17 增量修正管理页触发语义：工具栏新增“详情”，有选择时可用；卡片/文件列表点击只同步选择，双击只请求大窗口预览；侧栏关闭后切换工件保持关闭，已打开时继续跟随选择更新，无选择时自动关闭。共享侧栏的字段标签、值、路径文本统一为白色。Debug 构建通过；管理页 offscreen 与原生 Windows 均为 9 passed / 0 failed，预览页 offscreen 为 16 passed / 0 failed / 4 skipped（真实 OpenGL 专项按平台条件跳过）。
