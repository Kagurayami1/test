## 2026-07-07 14:23 - 拆分 agent 约束与开发索引

- 范围：新增根目录 `AGENTS.md`，调整 `docs/index.md`，补充 `docs/README.md` 的 QML 重构参考入口。
- 决策：将 worklog、测试、不取巧、结构继承、QML/后端边界等模型行为约束从开发路线图中移到 `AGENTS.md`；`docs/index.md` 只保留阶段、优先级、范围和完成标准。
- 验证：本次为文档拆分，未运行测试。
- 后续：后续每次代码或文档改动需按 `AGENTS.md` 追加本文件。

## 2026-07-07 15:34 - P1 阶段 QML 基础框架与应用壳开发

- 范围：
  - 新增 `welding_app/qml_app.py` 启动入口。
  - 新增 `welding_app/qml/` 目录结构。
  - 新增 `Theme.qml` 提取参考页面的 CSS 配色。
  - 新增 `App.qml`、`TitleBar.qml`、`MainToolbar.qml`、`PageRouter.qml`、`StatusBar.qml` 等外壳组件。
  - 提供 `generate_svgs.py` 脚本下载补充缺失的 SVG 图标。
- 决策：完全遵循 `docs/index.md` 中的 P1 阶段要求，摒弃了初期错误修改 QWidget 的路线，严格采用 QML 重构，并 1:1 提取了 `cankao/style.css` 的高度、间距、暗黑主题色。
- 验证：因执行环境权限限制无法直接 `run_command`，交由用户在 `robot-planning-sim` 环境下执行了 `python welding_app/qml_app.py`。应用已成功启动且无抛出异常。
- 后续：进入 P2 阶段构建 Python-QML Bridge 与 ViewModel，并接通后续业务数据流。

## 2026-07-07 15:43 - 修复 P1 阶段无边框与图标颜色问题

- 范围：修改 `App.qml`、`TitleBar.qml`、`ToolbarAction.qml`。
- 决策：
  - 针对“原版系统标题栏多余”导致比例失调和标题栏下沉的问题，在 `App.qml` 补充 `flags: Qt.Window | Qt.FramelessWindowHint` 实现无边框。
  - 针对“SVG 图标全是黑色”的问题，利用 QtQuick.Controls 的 `ToolButton` 内部支持 `icon.color` 的特性，巧妙将所有 `Image` 替换为透明背景的 `ToolButton`，从而直接将黑标着色为白/灰（随主题切换），无需引入第三方库或重新修改 SVG 文件。
  - 为 `TitleBar.qml` 添加拖拽 `MouseArea`，补齐无边框后的窗口拖拽移动能力。
- 验证：未运行测试。代码逻辑极简，依赖用户下一次界面运行验证。
- 后续：无边框和图标验证通过后，将启动 P2 阶段。

## 2026-07-07 15:57 - 完成 P2 阶段 QML Bridge 与 ViewModel

- 范围：新增 `welding_app/qml_bridge/`，包含 `AppBridge`、`TaskExecutionBridge`、`TelemetryBridge`、`LogModel`、`WorkpieceBridge`、`DeviceBridge` 和通用列表模型；修改 `welding_app/qml_app.py` 注入 Bridge；修改 `App.qml`、`TitleBar.qml`、`MainToolbar.qml`、`PageRouter.qml`、`StatusBar.qml`，让标题、时间、页面路由、状态栏和工具栏选中态从 Bridge 读取；补充 `tests/test_qml_bridge.py`。
- 决策：严格按 `docs/index.md` 的 P2 边界先整理数据出口，不提前进入 P3 的三栏工作台视觉实现；字段和页面 key 对齐 `docs/界面参考字典.md` 与 `cankao/script.js`；焊机、局部相机等未接入能力显示“未接入/未连接”，不伪装为真实在线。
- 验证：尝试执行 `python -c "from welding_app.qml_bridge import ..."` 和 `python -m pytest tests/test_config_defaults.py tests/test_app_runtime.py -q`，但当前 PowerShell 环境找不到 `python`、`py`、`pytest` 或 `conda` 命令，未能在本机完成测试运行。
- 后续：在 `robot-planning-sim` 环境下运行 `python -m pytest tests/test_qml_bridge.py -q` 和 `python welding_app/qml_app.py`；随后进入 P3，按 `cankao` 复刻任务执行主工作台。

## 2026-07-07 16:05 - 固化项目 .venv 入口

- 范围：使用 `D:\miniconda\envs\robot-planning-sim\python.exe -m venv --system-site-packages .venv` 创建项目本地虚拟环境；修改 `start.bat` 优先使用 `.venv\Scripts\python.exe`；新增 `start_qml.bat`；更新 `README.md` 的快速启动说明。
- 决策：当前 shell 的 PATH 没有 `python`、`py`、`conda`，但机器上存在 `D:\miniconda\envs\robot-planning-sim\python.exe`。为避免后续每次依赖 conda 激活，项目统一优先走 `.venv`；`.venv/` 已在 `.gitignore` 中忽略，不纳入版本控制。
- 验证：运行 `.venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py tests/test_config_defaults.py tests/test_app_runtime.py -q`，结果 `6 passed in 0.74s`；运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_app.py welding_app\qml_bridge\*.py`，通过。
- 后续：后续本机开发、测试和 QML 启动均优先使用 `.venv\Scripts\python.exe`、`start.bat` 或 `start_qml.bat`。

## 2026-07-07 16:11 - 修复 .venv 启动 QML 找不到 QtQuick 插件

- 范围：修改 `welding_app/qml_app.py`、`start_qml.bat`、`start.bat`。
- 决策：`.venv` 使用 `--system-site-packages` 继承 conda 环境里的 PySide6，`sys.base_prefix` 指向 `D:\miniconda\envs\robot-planning-sim`。启动时必须把该环境的 `Library\bin`、`Library\lib\qt6\plugins`、`Library\lib\qt6\qml` 加入 DLL/Qt 搜索路径，否则 `qquick2plugin.dll` 的依赖 DLL 会加载失败。
- 验证：设置 `QT_QPA_PLATFORM=offscreen` 后用 `.venv\Scripts\python.exe` 加载 `welding_app/qml/App.qml`，输出 `rootObjects= 1`；运行 `.venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py tests/test_config_defaults.py tests/test_app_runtime.py -q`，结果 `6 passed in 0.72s`；运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_app.py`，通过。
- 后续：如后续新增其他 Qt 模块，仍优先通过 `sys.base_prefix` 自动继承 conda Qt 运行时路径，不再手动依赖系统 PATH。

## 2026-07-07 16:41 - 完成 P3 任务执行主工作台 QML 复刻

- 范围：新增 `welding_app/qml/pages/TaskExecutionPage.qml`，新增 `welding_app/qml/panels/` 下的任务侧栏、右侧控制栏、底部监控和视口浮层，新增 `welding_app/qml/components/AccordionSection.qml`、`WeldTaskTable.qml`，修改 `PageRouter.qml` 接入任务执行页，并更新 `docs/index.md` 的 P3 状态。
- 决策：按 `cankao/index.html` 与 `style.css` 复刻三栏布局、右侧 Accordion、底部 200px 监控区、视口网格、系统状态浮层、播放控制浮层和 TCP 遥测浮层；任务表、模型选择、日志和按钮动作仍通过现有 Bridge 暴露，不在 QML 内写后端逻辑。焊机、局部相机等未接入能力继续显示为未接入或占位。
- 验证：设置 `QT_QPA_PLATFORM=offscreen` 后加载 `welding_app/qml/App.qml`，输出 `rootObjects= 1`；运行 `.venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py -q`，结果 `3 passed in 0.68s`。
- 后续：P4 开始前可在真实窗口模式人工检查 1280x720 和更大分辨率下的视觉细节；若要接真实 3D QWidget 视口，需要在 QML 外壳与 QWidget host 间单独设计承载方案。

## 2026-07-07 16:58 - 修复 P3 右侧滑条与任务选择交互

- 范围：修改 `welding_app/qml/panels/RightControlSidebar.qml` 和 `welding_app/qml/components/WeldTaskTable.qml`。
- 决策：右侧轴点动滑条改为固定行高、可收缩 Slider、右侧显示“拖动/静置 + 数值”，防止在 320px 侧栏内顶出边界；任务表行点击层下移到内容下方，让单行复选框可以直接点击选择或取消，同时保留点击行切换当前任务。
- 验证：设置 `QT_QPA_PLATFORM=offscreen` 后加载 `welding_app/qml/App.qml`，输出 `rootObjects= 1`；运行 `.venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py -q`，结果 `3 passed in 0.71s`。
- 后续：在真实窗口中复查右侧侧栏窄宽度下滑条文本是否需要进一步缩写。

## 2026-07-07 17:07 - 调整 P3 轴点动滑条数值显示语义

- 范围：修改 `welding_app/qml/panels/RightControlSidebar.qml` 中的 `SettingSlider`。
- 决策：拖动时不再在右侧显示“拖动”文本，而是在滑条蓝色进度/滑块附近显示数值气泡；松手静置后隐藏气泡，并在滑条右侧显示静态数值。
- 验证：设置 `QT_QPA_PLATFORM=offscreen` 后加载 `welding_app/qml/App.qml`，输出 `rootObjects= 1`；运行 `.venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py -q`，结果 `3 passed in 0.69s`。
- 后续：真实窗口中如果气泡与上方轴按钮间距仍偏紧，可再微调 `SettingSlider` 行高。

## 2026-07-07 17:15 - 修复 P3 滑条溢出、播放数值和全选进度

- 范围：修改 `welding_app/qml/panels/RightControlSidebar.qml`、`welding_app/qml/pages/TaskExecutionPage.qml`、`welding_app/qml/panels/WeldTaskSidebar.qml`、`welding_app/qml_bridge/task_execution_bridge.py` 和 `tests/test_qml_bridge.py`。
- 决策：右侧轴点动滑条改为自绘轨道、进度和手柄，避免 Qt 默认 Slider 焦点框/手柄溢出；顶部播放浮层的速度数值改为跟随 Slider 当前值；左侧底部进度改为基于选中任务数量，`全选任务` 后显示 `已选择: 8 / 8` 和 `任务进度: 100%`。
- 验证：设置 `QT_QPA_PLATFORM=offscreen` 后加载 `welding_app/qml/App.qml`，输出 `rootObjects= 1`；运行 `.venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py tests/test_config_defaults.py tests/test_app_runtime.py -q`，结果 `6 passed in 0.66s`；运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_bridge\task_execution_bridge.py`，通过。
- 后续：如后续要区分“执行完成进度”和“任务选择进度”，建议在左侧底部拆成两个明确标签，避免交互语义混淆。

## 2026-07-07 17:26 - 调整 P3 滑条拖动宽度与播放按钮状态

- 范围：修改 `welding_app/qml/panels/RightControlSidebar.qml`、`welding_app/qml/pages/TaskExecutionPage.qml` 和 `tests/test_qml_bridge.py`。
- 决策：右侧轴点动滑条拖动时保留右侧静置数值槽位，只改变透明度，确保拖动和静置时滑条宽度一致；顶部播放浮层将暂停和启动合并为同一个状态按钮，通过 `II`/`>` 图标和黄/蓝颜色表达运行状态；测试改为使用 `rowCount()` 计算总任务数，确认任务进度不是写死 `/8`。
- 验证：设置 `QT_QPA_PLATFORM=offscreen` 后加载 `welding_app/qml/App.qml`，输出 `rootObjects= 1`；运行 `.venv\Scripts\python.exe -m pytest tests/test_qml_bridge.py tests/test_config_defaults.py tests/test_app_runtime.py -q`，结果 `6 passed in 0.72s`；运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_bridge\task_execution_bridge.py`，通过。
- 后续：如果后续引入真实播放状态，应把 `PlaybackOverlay.running` 绑定到 Bridge 状态，而不是只在 QML 内部切换。
## 2026-07-08 00:00 - 完成 P4 工件管理页 QML 复刻
- 范围：新增 `WorkpieceManagerPage.qml`、`WorkpieceSidebar.qml`、`WorkpieceDetailPanel.qml`、`WorkpieceWeldToolbar.qml`、`WorkpieceCard.qml`，接入 `PageRouter.qml`；重写并增强 `WorkpieceBridge`；更新 `tests/test_qml_bridge.py` 和 `docs/index.md`。
- 决策：按 `D:\QHY\cankao` 参考页复刻左侧分类/工件列表、中间搜索与卡片网格、右侧详情预览、大窗口预览和焊缝高亮工具栏；QML 只消费 Bridge 模型，目录扫描、过滤、重命名、删除、导入能力继续留在 Python 层。
- 验证：运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py tests\test_config_defaults.py tests\test_app_runtime.py -q`，结果 `7 passed`；运行 Qt offscreen 加载 `App.qml` 并切到 `workpiece-mgr`，结果 `rootObjects=1`、扫描到 14 个工件；运行 `py_compile` 检查 `workpiece_bridge.py` 通过。
- 后续：QML 版大预览目前复刻参考页的外壳和焊缝工具栏，真实 PyVista/QWidget 几何视口仍按既定路线暂不迁入 QML；“新增”按钮先发出 Bridge action，若要完整文件选择体验可在下一阶段接 QML FileDialog 或保留 QWidget 导入入口。
## 2026-07-08 00:00 - 修复工件管理左侧选择不定位卡片
- 范围：修改 `WorkpieceSidebar.qml` 和 `WorkpieceManagerPage.qml`。
- 决策：左侧工件列表选中时将可见模型行号随 `workpiecePicked(row)` 传给页面，页面在 Bridge 选中态刷新后调用 `GridView.positionViewAtIndex(row, GridView.Contain)`，让中间卡片区自动滚动到所选工件。
- 验证：运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py tests\test_config_defaults.py tests\test_app_runtime.py -q`，结果 `7 passed`；运行 Qt offscreen 加载 `App.qml` 并切到 `workpiece-mgr`，结果 `rootObjects=1`、扫描到 14 个工件。
- 后续：如需更强可见性，可把定位模式从 `Contain` 调整为 `Center`，让所选卡片始终居中显示。
## 2026-07-08 00:00 - 强化工件列表选择后的卡片自动定位
- 范围：修改 `WorkpieceBridge`、`WorkpieceManagerPage.qml` 和 `tests/test_qml_bridge.py`。
- 决策：上一版只从左侧列表传递点击行号并调用 `GridView.positionViewAtIndex(..., Contain)`，在当前窗口布局下没有稳定滚动。改为 Bridge 暴露 `selectedVisibleIndex`，QML 监听 `selectionChanged` 后同时设置 `GridView.currentIndex`、调用 `positionViewAtIndex(..., Center)`，并按固定 `cellHeight`/列数显式计算 `contentY`。
- 验证：运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py tests\test_config_defaults.py tests\test_app_runtime.py -q`，结果 `7 passed`；运行 Qt offscreen 加载 `App.qml` 并切到 `workpiece-mgr`，结果 `rootObjects=1`；运行 `WorkpieceBridge().selectWorkpiece(12)`，输出 `Link_1_red2 12 14`。
- 后续：如果需要更明显的定位反馈，可在卡片选中后短暂闪烁边框或固定居中显示。
## 2026-07-08 10:00 - 完成 P5 设备/参数/报表 QML 页面

- 范围：新增 `DeviceManagementPage.qml`、`GlobalParamsPage.qml`、`ProductionReportPage.qml`；扩展 `DeviceBridge` 的设备状态、设备动作、全局焊接参数和生产报表占位模型；接入 `PageRouter.qml`、`MainToolbar.qml`、`qml_app.py`；补充 `tests/test_qml_bridge.py`；更新 `docs/index.md` 的 P5 状态。
- 决策：设备管理参考现有 QWidget `DeviceManagementPage` 的机器人/相机状态卡片、连接参数和动作入口；全局参数按 `cankao/index.html` 的焊接参数卡片复刻，其它参数页保持“开发中 / 占位页面”；生产报表按参考页三列统计布局复刻，使用 Bridge 演示数据，不伪装真实生产数据。
- 验证：运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_bridge\device_bridge.py welding_app\qml_app.py` 通过；运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py -q`，结果 `5 passed`；运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py tests\test_config_defaults.py tests\test_app_runtime.py -q`，结果 `8 passed`；使用 `QT_QPA_PLATFORM=offscreen` 加载 `welding_app/qml/App.qml` 并切换 `device-mgr`、`global-params-welding`、`global-params-system`、`report`，结果 `rootObjects=1`。
- 后续：P6 阶段再统一验收真实窗口视觉、入口切换策略、旧 QWidget 页面保留关系以及 README 截图/说明。
## 2026-07-08 10:20 - 修正全局参数工具栏下拉交互

- 范围：修改 `welding_app/qml/shell/MainToolbar.qml` 和 `welding_app/qml/pages/GlobalParamsPage.qml`。
- 决策：按参考图要求将工具栏 `全局参数` 从直接跳转改为下拉菜单；菜单包含标定参数、焊接参数、系统参数、工件参数、安全参数。点击 `焊接参数` 进入独立焊接参数页，其它参数页继续显示“页面开发中，暂时占位”。
- 验证：运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_app.py welding_app\qml_bridge\device_bridge.py` 通过；运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py tests\test_config_defaults.py tests\test_app_runtime.py -q`，结果 `8 passed`；使用 `QT_QPA_PLATFORM=offscreen` 加载 `App.qml` 并切换五个 `global-params-*` 子页，结果 `rootObjects=1`。
- 后续：真实窗口里可再人工确认下拉菜单位置是否与参考图完全贴合。
## 2026-07-08 10:35 - 恢复焊接参数页完整卡片内容

- 范围：重写 `welding_app/qml/pages/GlobalParamsPage.qml` 的焊接参数页面布局。
- 决策：焊接参数页保留为全局参数下的独立子页，但页面内容恢复为参考图结构：顶部标题和保存按钮、参数列表标题、8 个两列参数卡片、底部参数说明。其它全局参数子页仍显示“页面开发中，暂时占位”。
- 验证：运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_app.py welding_app\qml_bridge\device_bridge.py` 通过；运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py tests\test_config_defaults.py tests\test_app_runtime.py -q`，结果 `8 passed`；使用 `QT_QPA_PLATFORM=offscreen` 加载 `App.qml` 并切换到 `global-params-welding`，结果 `rootObjects=1`、`paramRows=8`。
- 后续：真实窗口中再检查两列卡片在 1080p 与 720p 高度下的滚动和间距。
## 2026-07-08 10:50 - 修复焊接参数卡片与报表交互显示

- 范围：修改 `welding_app/qml/pages/GlobalParamsPage.qml` 和 `welding_app/qml/pages/ProductionReportPage.qml`。
- 决策：焊接参数卡片区从 `GridLayout + Repeater` 改为显式高度的 `GridView`，避免真实窗口中卡片区高度被压成 0；生产报表右侧信息统计改为固定两列统计格，展示完整统计模型；`生产日报`、`生产月报` 改为可点击切换的页签，标题和清空/打印动作随当前页签变化。
- 验证：运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_app.py welding_app\qml_bridge\device_bridge.py` 通过；运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_bridge.py tests\test_config_defaults.py tests\test_app_runtime.py -q`，结果 `8 passed`；使用 `QT_QPA_PLATFORM=offscreen` 加载 `App.qml` 并切换 `global-params-welding`、`report`，结果 `rootObjects=1`、`paramRows=8`、`statRows=11`。
- 后续：真实窗口中再人工确认日报/月报点击后的视觉选中态和统计格滚动手感。

## 2026-07-08 17:42 - 增加 AI 辅助图标动画组件

- 范围：新增 `welding_app/qml/components/AIAssistButton.qml`，修改 `welding_app/qml/shell/TitleBar.qml` 引入该组件。
- 决策：按 `cankao/AIicon.html` 和 `cankao/AIicon.css` 完全复刻 AI 辅助按钮在悬浮时的宽度展开、SVG 旋转与分层颜色渐变、文本浮现动画。为独立控制图标深浅部分的颜色，使用 `QtQuick.Shapes` (PathSvg) 原生绘制。按照参考要求放置在 `TitleBar.qml`（对应参考页面 Header）的当前用户与当前时间之间，严格不侵入其他业务逻辑。
- 验证：纯 QML 视觉组件改动，未运行测试。
- 后续：在真实窗口确认 SVG 图标渲染缩放是否平滑。

## 2026-07-09 10:01 - 修复工件详情栏关闭与 QML/QWidget 浮层遮挡

- 范围：修改 `WorkpieceManagerPage.qml`、`TaskExecutionPage.qml`、`MainToolbar.qml`、`qml_app.py`、`test_qml_hybrid_window.py` 和 `docs/index.md`；新增 `hybrid_viewport.py`、`qt_runtime.py`。
- 决策：工件详情栏的开关改为独立 UI 状态，不再用已关闭工件路径推导显示状态；QML/MuJoCo 混合层改为由 QML 项通过 `hybridViewportOverlay` 注册实际浮层几何，Python 协调器只生成 QWidget 遮罩，不再硬编码系统状态、TCP 或“全局参数”菜单的位置和业务名称；协调器从启动文件拆出，并通过回调注入页面激活策略；Qt DLL/QML 插件路径配置也独立为无 Qt 依赖的前置模块。
- 验证：运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_app.py welding_app\hybrid_viewport.py welding_app\qt_runtime.py` 通过；运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_hybrid_window.py tests\test_qml_bridge.py -q`，结果 `12 passed`；拆分后第一次完整测试因测试先于运行时路径配置加载 PySide6，出现 Windows 原生 DLL 异常，补齐 `qt_runtime.py` 前置配置后独立复跑 `.venv\Scripts\python.exe -m pytest -q`，结果 `112 passed, 1 skipped`；Qt offscreen 实例化 `QmlHybridWindow`，确认详情栏关闭后 `visible=false`，全局参数菜单实际区域 `(503, 86, 124, 188)` 已从仿真 QWidget 遮罩扣除。
- 后续：需要在目标显卡/真实窗口下人工确认菜单动画和 MuJoCo OpenGL 合成效果；后续新增任何跨仿真视口 QML 浮层时，只需注册 `hybridViewportOverlay`，无需修改 Python 协调器。

## 2026-07-09 10:17 - 重构全局参数浮层并补齐系统状态方向指示

- 范围：新增 `GlobalParamsMenu.qml`、`ViewCube.qml`；修改 `AppContent.qml`、`MainToolbar.qml`、`TaskExecutionPage.qml`、`WorkpieceManagerPage.qml` 和 `docs/index.md`。
- 决策：上一版仍使用 `QtQuick.Controls.Popup`，它属于 Controls Overlay 层，在真实 QQuickWidget/QWidget 混合窗口中不能保证与普通 QML 浮层使用相同合成路径。本次移除 Popup，将全局参数菜单改为 `AppContent` 直属的普通 QML `Rectangle`，与系统状态、TCP、视向浮层统一通过 `hybridViewportOverlay` 注册；系统状态显式提高层级，原 FRONT 占位块替换为带 X/Y/Z 三轴的 `ViewCube`；工件详情栏改为监听 `WorkpieceBridge.selectionChanged`，每次用户选择（包括同一工件）都重新展开。
- 验证：运行 `.venv\Scripts\python.exe -m pytest tests\test_qml_hybrid_window.py tests\test_qml_bridge.py -q`，结果 `12 passed`；运行完整 `.venv\Scripts\python.exe -m pytest -q`，结果 `112 passed, 1 skipped`；Qt offscreen 鼠标点击真实“全局参数”按钮后确认菜单为普通 `GlobalParamsMenu_QMLTYPE`、成功显示，实际遮罩区域为 `(841, 86, 124, 188)`；关闭详情栏后再次选择当前工件，运行时断言详情栏重新可见；系统状态和 92×92 的三轴视向组件均被注册为跨视口浮层。
- 后续：仍需在目标显卡的真实窗口中确认最终像素合成；如果后续需要“点击仿真空白区域关闭菜单”，应由窗口级输入协调器统一处理，不能重新引入 Controls Popup。

## 2026-07-09 10:32 - 消除工件选择递归和 delegate 作用域错误

- 范围：修改 `workpiece_bridge.py`、`WorkpieceSidebar.qml`、`WorkpieceManagerPage.qml`、`test_qml_bridge.py` 和 `docs/index.md`。
- 决策：原实现把缩略图加载完成也通过 `selectionChanged` 通知，QML 的选择处理器又请求缩略图，形成 `selectionChanged -> requestSelectedThumbnail -> selectionChanged` 递归；现拆出 `selectedThumbnailChanged`，选择信号只管理选中态和详情栏，缩略图信号只刷新详情数据。卡片 delegate 不再跨组件边界访问页面 `root`，而是通过 `GridView.view` 把激活事件交给页面统一编排；左侧列表也只上报点击，不再同时直接操作 Bridge。
- 验证：运行 `.venv\Scripts\python.exe -m py_compile welding_app\qml_bridge\workpiece_bridge.py` 通过；运行相关测试结果 `13 passed`；完整 `.venv\Scripts\python.exe -m pytest -q` 结果 `113 passed, 1 skipped`；Qt offscreen 关闭详情栏后使用真实鼠标事件点击 GridView 卡片，详情栏重新显示，并捕获确认没有 `RangeError`、`ReferenceError` 或 `Maximum call stack`。
- 后续：工件选择、缩略图生成和页面显示现在由独立信号负责；后续新增加载状态时不得复用 `selectionChanged` 作为通用刷新信号。

## 2026-07-09 10:50 - 按老页面层级重构仿真浮层合成

- 范围：修改 `hybrid_viewport.py`、`qml_app.py`、`AppContent.qml`、`PageRouter.qml`、`TaskExecutionPage.qml`、`test_qml_hybrid_window.py` 和 `docs/index.md`。
- 决策：原补丁通过在仿真 QWidget 上挖洞露出下层 QML，虽然能避免遮挡，但半透明面板下方不再是 3D 内容，且依赖 80 ms 轮询同步。现改为与 `start.bat` 老 QWidget 页面相同的层级方向：仿真 QWidget 完整渲染在下，透明 QQuickWidget 在上；QML 遮罩仅保留应用外壳和声明了 `hybridViewportOverlay` 的浮层区域，视口其余区域显示仿真并透传鼠标事件。Python 协调器仍只处理几何与层级，不识别系统状态或菜单业务；同步改为页面、菜单和尺寸变化触发的合并更新。
- 验证：相关测试 `14 passed`；Qt offscreen 真实实例中确认系统状态、播放控制、X/Y/Z 视向、TCP 和全局参数菜单共 5 个区域进入 QML 顶层遮罩，视口中心不在 QML 遮罩内，仿真控件及其 GL 子控件均无挖洞遮罩；真实鼠标事件可打开/关闭“全局参数”，切换到工件页后仿真隐藏且 QML 恢复完整遮罩。
- 后续：最终半透明像素与目标显卡驱动有关，仍应使用 `start_qml.bat` 在目标机做一次人工视觉验收。

## 2026-07-09 11:07 - 视向三轴跟随仿真镜头旋转

- 范围：修改 `robot_demo_pyside6.py`、`simulation_view.py`、`simulation_bridge.py`、`ViewCube.qml`、`TaskExecutionPage.qml`、`test_qml_bridge.py`、`docs/index.md`。
- 决策：MuJoCo 控件仅在自由相机方位角或俯仰角变化时发布旋转状态，`SimulationView` 转发信号，`SimulationBridge` 暴露与具体 3D 后端无关的 `cameraAzimuth`、`cameraElevation` 属性；QML 使用相机屏幕平面的 right/up 基向量投影世界 X/Y/Z 三轴。平移、缩放不改变方向轴，拖动旋转、模型视角重置和点云聚焦会更新。
- 验证：相关测试 `14 passed`；Qt offscreen 完整链路验证中，从实际 `MuJoCoGLWidget` 发布相机角度后，Bridge 从 `135°/-22°` 更新到 `45°/-10°`，ViewCube 的 X/Y/Z 端点坐标同步改变。
