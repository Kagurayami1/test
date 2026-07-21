# B00 旧项目迁移基线

本基线冻结于 2026-07-14，事实源是旧项目当前工作树和 `main_qml.py` 启动的混合界面，不以历史 README 或旧截图代替实际运行结果。

## 代码与工作树键点

- 旧项目 HEAD：`dab2bf394bdf2ec09f796b6c4121bd9927e15df8`。
- 启动主线：`main_qml.py -> welding_app.qml_app.main -> QmlHybridWindow`。`main.py` 只是兼容入口。
- 工作树不干净：19 个已跟踪文件统计为 689 行增加、452 行删除；另有大量已删除的 `pytest_tmp/` 夹具和未跟踪新文件。
- 已跟踪差异范围：`README.md`、`docs/`、`pyproject.toml`、`tests/test_geometry_view.py`、`tests/test_qml_bridge.py`、工件目录/缩略图/预览相关 Python、`qml_app.py`、`app_bridge.py`、`workpiece_bridge.py`、`geometry_view.py`，并删除了 `WorkpieceWeldToolbar.qml` 和 `resources/stl/Link_2_red2.STL`。
- 未跟踪差异范围：新的 QML 预览栈/请求/缩略图/VTK 测试，`workpiece_geometry_preview_page.py`、`workpiece_preview_controller.py` 和 `resources/stl/Link_2_red2233.STL`。
- 复核命令：`git -c safe.directory=D:/QHY/visiable-weld-robot -C D:/QHY/visiable-weld-robot status --short`。迁移时必须使用这个当前工作树，不能回退到 HEAD 猜测行为。

## 可视基线索引

| 对象 | 证据 | 备注 |
|---|---|---|
| 混合主窗口/任务执行 | [legacy-hybrid-page-task-exec.png](screenshots/legacy-hybrid-page-task-exec.png) | 真实 Windows 图形环境，包含 MuJoCo 子视口 |
| 工件管理 | [legacy-hybrid-page-workpiece-mgr.png](screenshots/legacy-hybrid-page-workpiece-mgr.png) | 当前目录扫描、缩略图和详情面板 |
| 设备管理 | [legacy-hybrid-page-device-mgr.png](screenshots/legacy-hybrid-page-device-mgr.png) | 状态和动作是占位桥接，不代表真实在线 |
| 全局参数 | [legacy-hybrid-page-global-params-welding.png](screenshots/legacy-hybrid-page-global-params-welding.png) | 截取焊接参数分类；数值是内存演示值 |
| 生产报表 | [legacy-hybrid-page-report.png](screenshots/legacy-hybrid-page-report.png) | 报表数据为静态演示数据 |
| 工件大预览原生 VTK | [legacy-workpiece-large-preview.png](screenshots/legacy-workpiece-large-preview.png) | 屏幕级截图，保留原生 VTK 点云子窗口 |
| 工件大预览壳层 | [legacy-workpiece-large-preview-shell.png](screenshots/legacy-workpiece-large-preview-shell.png) | QWidget 合成截图，用于核对标题栏、焊缝工具栏和状态栏 |
| 独立路径规划工作台 | [legacy-tool-path-planning.png](screenshots/legacy-tool-path-planning.png) | `moveit_gui/`，真实 Windows VTK 截图 |
| 独立工件配准 | [capture-result-registration.json](screenshots/capture-result-registration.json) | 当前旧项目 `.venv` 缺少 `open3d`，入口启动失败；没有伪造可运行截图 |
| 焊缝再生 CLI | [legacy-tool-weld-regen-help.txt](legacy-tool-weld-regen-help.txt) | `python -m weld_regen_tool --help` 的当前输出 |

`legacy-page-*.png` 是纯 QML 轻量捕获，只用于布局诊断。最终 1:1 对照优先使用上表的 `legacy-hybrid-page-*.png`。捕获工具为 `REMAKE/tools/capture_legacy_baseline.py`，路径通过参数传入，不写入旧项目。

## 主界面动作真实状态

| 区域/动作 | 状态 | 当前行为 |
|---|---|---|
| 标题栏拖动、最小化、最大化、关闭 | 有效 | `QmlHybridWindow` 处理原生窗口动作 |
| 工件管理、任务执行、焊机/设备、全局参数、生产报表 | 有效 | 切换五个主页面；全局参数下拉切换五个分类 |
| 文件、打开、导入工件（顶部）、回原点、初定位、寻缝器、点云重建、端部自动图、PLC、偏移补偿、离线编程、帮助 | 未接入 | `MainToolbar.qml` 只有外观，没有 `onClicked` 业务处理 |
| 伺服状态高亮 | 演示 | 固定 `isActive: true`，不是实时伺服状态 |
| 工件扫描、搜索、筛选、刷新、导入、重命名、删除、缩略图、大预览 | 有效 | 读写旧项目工件目录；大预览为独立原生 VTK 页面 |
| 焊缝下拉、高亮、下一条、全部显示、隐藏 | 有效 | 从 `.welds.json` 读取并控制大预览叠加 |
| 任务表选择/全选、进度、日志、IO 灯 | 演示 | `TaskExecutionBridge` 和桥接 Model 的内存数据，不是生产任务或实时 IO |
| 模型加载、复位、仿真暂停/继续/停止、仿真运行、仿真关节测试 | 有效（仅仿真） | 直接调用 `SimulationBridge` 和 MuJoCo 视图；不发送真机命令 |
| 开始任务 | 未接入 | 只发出未被主线消费的 `actionRequested` 并追加日志 |
| 拍照保存、查看采集结果、清除仿真叠加 | 未接入 | QML 主线中只发出无消费者的桥接事件 |
| 仿真单步前进/后退 | 未接入 | 桥接明确记录 `step playback is not wired yet` |
| 焊接参数输入、轴点动和速度滑条 | 未接入 | 控件存在，没有安全命令链路 |
| 设备刷新、机器人/相机连接、断开、上电、使能、采集 | 未接入 | `DeviceBridge` 只发事件，`main_qml.py` 主线没有连接处理器；不得解读为真实硬件在线 |
| 全局参数编辑/重置 | 演示 | 只修改内存 Model；“保存”事件无持久化消费者 |
| 日报/月报切换 | 演示 | 数据全部是 `DeviceBridge` 静态演示值 |
| 报表清空/打印 | 未接入 | 只发出无消费者的事件 |
| 主界面焊缝路径规划 | 已移除 | 不得在主界面复原；仅在独立 `moveit_gui/` Todo 中迁移 |

## 数据与后端边界

- 真实文件数据：工件 STL/PCD、`.welds.json`、位姿结果、叠加配置、MuJoCo XML。
- 演示数据：任务表、焊接参数、设备概览、日志/IO 初始值和生产报表。
- 真实运行后端：MuJoCo 视图、工件原生 VTK 预览、工件目录文件操作。
- 未接入主线：机器人/相机实时连接、安全动作、采集、任务执行、参数持久化和报表持久化。
- 旧 QML 工具栏使用了 `file:///d:/QHY/visiable-weld-robot/...` 绝对图标路径；这是需要在 C++ 项目中消除的结构缺陷，不是应复制的设计。
