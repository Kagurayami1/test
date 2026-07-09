# QML 界面重构开发索引

本文是 `visiable-weld-robot` 后续 QML 界面重构的开发索引，用来约定优先改什么、分几部分改、每段主题是什么、完成标准是什么，以及当前是否完成。

## 核心结论

- 版面 UI 设计完全参考 `cankao/`。
- 字段、模块、QML 命名优先参考 `docs/界面参考字典.md`。
- 现阶段采用“QML 外壳 + Python 业务后端 + 保留现有 QWidget 3D 视口”的渐进式路线。
- 不先重写 MuJoCo、PyVista、硬件、点云、工件 IO 等后端能力。
- 先做用户第一眼看到的主工作台，再做工件管理、设备管理、参数和报表。

## 协作约束入口

Agent 的开发行为、记录方式、测试要求、结构继承规则统一放在仓库根目录 `AGENTS.md`。本文只维护开发阶段、优先级和完成标准。

## 总体分期

| 阶段 | 主题 | 优先级 | 当前状态 | 完成标准 |
| --- | --- | --- | --- | --- |
| P0 | 参考定标与字典 | 最高 | 已完成 | 已有 `docs/界面参考字典.md`，并在本文建立开发顺序。 |
| P1 | QML 基础框架与应用壳 | 最高 | 已完成 | 能启动 QML 空壳，静态版面与 `cankao` 主框架一致。 |
| P2 | Python-QML Bridge 与 ViewModel | 最高 | 已完成 | QML 不直接读后端细节，通过 Bridge 获取页面、任务、日志、状态、模型列表。 |
| P3 | 任务执行主工作台 | 最高 | 已完成 | 主页面按 `cankao` 完成三栏布局、右侧 Accordion、底部监控、视口浮层。 |
| P4 | 工件管理页 | 高 | 已完成 | 左分类、中卡片、右详情、大窗口预览与参考页一致，复用现有工件扫描能力。 |
| P5 | 设备管理、全局参数、生产报表 | 中 | 已完成 | 次级页面可从工具栏进入，已完成参考布局和可用数据占位。 |
| P6 | 收口、验收与迁移清理 | 中 | 已完成 | QML 入口可稳定运行；旧 QWidget 页面决定保留、下线或仅作兼容入口。 |

## P0 参考定标与字典

**主题**：统一“参考页面语言”和“当前项目语言”。

**已完成内容**

- 新增 `docs/界面参考字典.md`。
- 对齐 `cankao` 中的应用壳、工具栏、任务执行页、右侧控制栏、底部监控、工件管理、生产报表、参数页。
- 标出当前项目对不上的地方，例如焊机未接入、轴点动缺失、全局/局部相机未拆分、右侧控制栏尚非 Accordion。

**状态**：已完成。

## P1 QML 基础框架与应用壳

**主题**：先搭出能运行、能看、能路由的 QML 空壳。

**优先改动**

1. 新增 QML 入口。
2. 新增 QML 目录结构。
3. 建立主题色、字体、间距、状态色。
4. 复刻 `cankao` 的应用框架：标题栏、工具栏、页面容器、状态栏。

**建议文件**

```text
welding_app/
  qml_app.py
  qml/
    App.qml
    theme/Theme.qml
    shell/TitleBar.qml
    shell/MainToolbar.qml
    shell/ToolbarGroup.qml
    shell/ToolbarAction.qml
    shell/PageRouter.qml
    shell/StatusBar.qml
```

**开发顺序**

1. `qml_app.py`：启动 `QGuiApplication` / `QQmlApplicationEngine`。
2. `Theme.qml`：从 `cankao/style.css` 提取颜色变量与尺寸。
3. `App.qml`：建立全屏根布局。
4. `TitleBar.qml`：logo、软件名、当前用户、时间、窗口按钮。
5. `MainToolbar.qml`：文件、设备、视觉/点云、全局参数、帮助等分组。
6. `StatusBar.qml`：日志状态、TCP、电流电压、当前状态、版本。

**完成标准**

- 可通过新入口启动 QML 窗口。
- 版面比例、暗色主题、工具栏分组和 `cankao` 完全一致。
- 暂不要求接入真实数据，但所有文案和命名必须参考字典。

**状态**：已完成。

## P2 Python-QML Bridge 与 ViewModel

**主题**：先把数据出口整理好，再让 QML 消费，避免 QML 直接缠住后端。

**优先改动**

1. 建立 QML 可调用的 Bridge 层。
2. 建立列表模型和状态模型。
3. 将现有 `main_window.py` 中的部分业务编排逐步下沉到 Bridge/Controller。

**建议文件**

```text
welding_app/
  qml_bridge/
    app_bridge.py
    task_execution_bridge.py
    workpiece_bridge.py
    device_bridge.py
    telemetry_bridge.py
    log_model.py
```

**第一批 Bridge**

| Bridge | 主题 | 数据/动作 |
| --- | --- | --- |
| `AppBridge` | 应用级状态 | 当前页面、版本、用户、时间、窗口动作。 |
| `TaskExecutionBridge` | 任务执行页 | 焊缝任务、选中状态、工艺号、执行按钮、相机采集、模型加载。 |
| `TelemetryBridge` | 视口浮层和状态栏 | TCP、电流电压、机器人/相机/焊机状态。 |
| `LogModel` | 日志和报警 | 运行日志、报警信息、IO 状态。 |
| `WorkpieceBridge` | 工件管理 | 分类树、工件列表、详情、预览、高亮焊缝。 |
| `DeviceBridge` | 设备管理 | 机器人/相机连接、上下电、使能、参数。 |

**完成标准**

- QML 页面只通过 Bridge 调用业务动作。
- QML 列表使用模型，不在 QML 中硬编码任务/工件数据。
- 现有后端测试不因 Bridge 新增而破坏。

**状态**：已完成。

## P3 任务执行主工作台

**主题**：优先完成用户打开软件第一眼看到的生产/仿真主界面。

**范围**

```text
qml/pages/TaskExecutionPage.qml
qml/panels/WeldTaskSidebar.qml
qml/panels/RightControlSidebar.qml
qml/panels/BottomMonitorPanel.qml
qml/panels/SystemStatusOverlay.qml
qml/panels/TcpTelemetryOverlay.qml
qml/components/AccordionSection.qml
qml/components/WeldTaskTable.qml
```

**开发顺序**

1. 主三栏布局：左侧任务栏、中间视口和底部监控、右侧控制栏。
2. 左侧焊缝任务：工件选择、焊缝组、任务表、进度。
3. 中心视口外壳：仿真/点云切换、系统状态浮层、播放控制浮层、TCP 遥测。
4. 右侧 Accordion：相机控制、仿真模型、仿真关节测试、执行控制、焊接参数、轴点动、轴监视。
5. 底部监控：运行日志、报警信息、IO 状态监控。
6. 接 Bridge：让按钮、勾选、任务选择、日志和状态能跑通。

**关键策略**

- `SimulationView` / `GeometryView` 保留 QWidget 体系；任务执行页已通过 `QQuickWidget` 混合承载现有 MuJoCo `SimulationView`，QML 负责外壳、浮层和控制层。
- 轴点动、轴监视当前没有完整主界面后端，第一版只做占位或只读显示，不接真实运动命令。
- 焊机、电流、电压没有真实接入时，显示“未接入”或“模拟值”。

**完成标准**

- 静态版面与 `cankao` 主任务页一致。
- 焊缝任务列表可显示真实/模拟任务，选择和全选能影响 ViewModel。
- 相机采集、查看采集结果、叠加到仿真、清除叠加结果可调用现有逻辑。
- 模型加载、复位、暂停、继续、停止、仿真运行按钮可调用现有逻辑或明确提示功能状态。
- 底部日志能追加运行信息。

**状态**：已完成。

## P4 工件管理页

**主题**：把现有工件管理能力迁到参考页的左中右结构。

**范围**

```text
qml/pages/WorkpieceManagerPage.qml
qml/panels/WorkpieceSidebar.qml
qml/panels/WorkpieceDetailPanel.qml
qml/components/WorkpieceCard.qml
qml/panels/WorkpieceWeldToolbar.qml
```

**开发顺序**

1. 左侧分类和工件列表。
2. 中间卡片网格、搜索、增删改刷工具栏。
3. 右侧详情面板：名称、路径、格式、大小、修改时间、状态。
4. 大窗口预览页面。
5. 焊缝高亮工具条：高亮设定、下一条、显示全部、隐藏。

**复用能力**

- 工件扫描：`welding_app/io/stl_catalog.py`
- 焊缝文件：`welding_app/io/welds_catalog.py`
- 几何加载：`welding_app/views/geometry_view.py`
- 现有 QWidget 页：`welding_app/widgets/workpiece_manager_page.py`

**完成标准**

- 显示内容和交互结构与 `cankao` 工件管理页一致。
- 能扫描 `resources/stl/` 并显示 STL/PCD。
- 新增、重命名、删除、刷新动作能复用现有能力。
- 大预览可显示工件，焊缝 sidecar 可被识别。

**状态**：已完成。

## P5 设备管理、全局参数、生产报表

**主题**：完成非主工作台页面的 QML 化，先保证入口和布局，再逐步接真实数据。

**设备管理**

- 入口：工具栏设备/状态相关按钮。
- 参考：当前 `DeviceManagementPage` 的设备卡片和连接能力。
- 第一版目标：机器人、相机连接状态、连接/断开、上下电、使能、相机参数。
- 状态：已完成。

**全局参数**

- 入口：工具栏 `全局参数` 下拉。
- 子页：标定参数、焊接参数、系统参数、工件参数、安全参数。
- 第一版目标：焊接参数可编辑；其他参数可占位但需标明开发中。
- 状态：已完成。

**生产报表**

- 入口：工具栏 `生产报表`。
- 第一版目标：复刻参考页面统计布局，使用演示数据或 Bridge 占位数据。
- 后续目标：接真实任务执行、焊缝数量、焊接长度、故障次数等数据源。
- 状态：已完成。

**完成标准**

- 工具栏可以进入所有页面。
- 所有页面视觉风格统一参考 `cankao`。
- 没有真实后端的数据必须标注占位/模拟，不显示成真实状态。

## P6 收口、验收与迁移清理

**主题**：让 QML 版本变成可长期维护的主入口，而不是一个并行 demo。

**重点工作**

1. 入口选择：`main.py` 继续保留旧 QWidget 兼容入口，`main_qml.py` 作为 QML 长期维护入口，`start_qml.bat` 指向该入口。
2. 旧 QWidget 页面处理：主任务页保留 `SimulationView` 作为 QML 混合视口 host，其它旧 QWidget 页面作为兼容/回退入口保留。
3. 样式清理：QML 主题归 `Theme.qml`，旧 QSS 只服务旧 QWidget。
4. 文档补齐：README、启动方式、开发规范、对不上的能力清单。
5. 验收截图：主任务页、工件管理页、设备页、参数页、报表页；当前用 offscreen 加载与专项测试替代自动截图，真实窗口仍建议人工复核。

**完成标准**

- QML 主入口稳定启动。
- 主工作流可以从任务执行到工件预览、设备查看、参数入口闭环。
- 工件管理页可以显示 `resources/stl/` 中具体 STL 的真实缩略图；PCD 保持类型占位。
- 现有核心测试通过，至少运行与改动相关的测试。
- 新旧入口关系在 README 中写清楚。

**状态**：已完成。

## 当前优先级清单

| 顺序 | 任务 | 目标文件/目录 | 状态 |
| --- | --- | --- | --- |
| 1 | 建立 QML 入口和目录 | `welding_app/qml_app.py`、`welding_app/qml/` | 已完成 |
| 2 | 建立主题与应用壳 | `Theme.qml`、`App.qml`、`shell/` | 已完成 |
| 3 | 复刻顶部标题栏和分组工具栏 | `TitleBar.qml`、`MainToolbar.qml` | 已完成 |
| 4 | 建立基础 Bridge | `qml_bridge/app_bridge.py` | 已完成 |
| 5 | 做任务执行页静态布局 | `TaskExecutionPage.qml` | 已完成 |
| 6 | 接焊缝任务、日志、状态模型 | `task_execution_bridge.py`、`log_model.py` | 已完成 |
| 7 | 接右侧控制动作 | `RightControlSidebar.qml`、`TaskExecutionBridge` | 已完成 |
| 8 | 做工件管理 QML 页 | `WorkpieceManagerPage.qml`、`workpiece_bridge.py` | 已完成 |
| 9 | 做设备/参数/报表 QML 页 | `DeviceManagementPage.qml`、`GlobalParamsPage.qml`、`ProductionReportPage.qml` | 已完成 |
| 10 | 验收和入口切换 | `main_qml.py`、`README.md`、测试 | 已完成 |

## 暂缓和占位项

| 项 | 原因 | 当前处理 |
| --- | --- | --- |
| 纯 QML 3D 视口 | MuJoCo/PyVista 当前是 QWidget/OpenGL 体系，直接迁移风险高 | 不重写为纯 QML；当前通过 `QQuickWidget` 混合承载 QWidget `SimulationView`，模型加载、复位、暂停/继续和仿真关节测试已接入。 |
| 轴点动真实控制 | 当前主界面没有完整真实运动命令链，安全风险高 | 先占位或只读，接真实命令前单独评审。 |
| 轴监视面板 | 当前无独立 UI，需从硬件轮询整理数据 | 二期接 Bridge。 |
| 焊机真实状态 | 焊机后端未接入 | 显示未接入或模拟值。 |
| 全局/局部相机拆分 | 当前硬件层主要是一套相机后端 | 先统一为相机状态，后续按设备接入拆分。 |
| 气保压检测 | 设备含义与当前“气动保护盖”不完全一致 | 保留字段，等待业务确认。 |

## 新添加需求
| 项 | 要求 | 处理方法 |
| “任务执行” 页 | 状态（下）/工件（左）/右侧功能栏，不能拉伸、隐藏（关闭） | 完成全部UI界面后单独设计4 |
| 标题栏 | 加入AI图标，在admin和时间之间 | 完成全部UI界面后单独设计3 |
| 标题栏 | “邦普自动化图标”左对齐，“邦普自动化工业焊接软件”居中 | 完成全部UI界面后单独设计0 |
| 项目资产 | 项目引用icon、svg迁移至assets下相应文件夹下，必要时考虑不同比例、分辨率下的替换 | 完成全部UI界面后单独设计2 |
| 标题栏 | 全屏和缩小的表现有问题 | 完成UI后单独设计1 |
| “任务执行页”状态栏 | “运行日志”“报警信息”“io”等相关内容不能选中复制 | 完成全部UI界面后单独设计5 |

## 存在的问题
1. 工件列表->大窗口预览。预览不该是图片，而应该是如同simulation view的可拖动放缩页面。 ×
2. 工件列表->右侧边栏无法关闭。✅ 已修复：详情栏可关闭；关闭后点击同一或任意工件会由选择事件重新展开；选择与缩略图更新信号已拆分，避免递归。
3. 工件列表 对工件进行重命名后无法加载工件略缩图、大窗口预览。 ×
4. 任务执行页，输入输出信号是写死的。 ×
5. tcp位姿没绑定模型（和simulation view） ×
6. 系统状态页估计是被覆盖了，参考start.bat的方法让他在simulation view上方。xyz轴指向也没在。✅ 已修复：3D QWidget 保持在下层完整渲染，系统状态和 X/Y/Z 视向组件作为已注册 QML 浮层置顶；方向轴跟随 MuJoCo 镜头方位角、俯仰角实时旋转。
7. 仿真关节测试需要先回车，再点关节运动到该点，违反操作直觉。 ×
8. 任务执行页，功能栏“全局参数”展开被覆盖在了simulation view下一层。✅ 已修复：下拉菜单与视口浮层使用同一注册机制；任务执行页只为已注册区域保留 QML 顶层，其他页面保持原 QML 合成路径。
9. 硬编码问题
