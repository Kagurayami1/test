# 09RobotPlanningSim

邦普工业自动化焊接执行软件。项目基于 PySide6 构建桌面端执行界面，集成 MuJoCo 机器人仿真、PyVista 几何显示、PCD/STL 工件预览、TCP 轨迹显示、焊缝任务选择、工艺参数设置、真实机器人/相机接入、运行日志和 IO 状态监控。

这份 README 面向新接手开发者，目标是让你快速知道：项目怎么启动、主流程怎么跑、每个目录和文件负责什么、常见修改应该从哪里入手。

## 2026-05 更新摘要

近期主要能力：

- **JAKA A5 仿真**：`assets/jaka_A5/`，已注册到 `AVAILABLE_MODELS`，支持按 link 配色。
- **硬件抽象层**：`welding_app/backend/hardware/`，机器人/相机工厂、常驻连接、状态探测；后端由 `QIYU_ROBOT_BACKEND`、`QIYU_CAMERA_BACKEND` 等环境变量配置。
- **实机同步仿真**：关节镜像写 `qpos`；TCP 同步走 `tcp_sync/`（vendor 轴修正 + `tcp_calib.json` + site IK）。
- **相机点云仿真叠加**：与 `3d_reconstruction` 相同手眼链 `P_B = T_B_E · T_E_C · P_C`，详见 [`docs/点云仿真叠加说明.md`](docs/点云仿真叠加说明.md)。
- **标定资源**：`assets/calibration/EHMatrix.txt`（手眼）、`point_cloud_overlay.json`（叠加微调，可选）。

## 快速启动

推荐使用项目已有的 `robot-planning-sim` Conda 环境。

```powershell
conda activate robot-planning-sim
cd /d D:\visiable-weld-robot
python main.py
```

如果不想切换当前 shell 环境，也可以直接通过 `conda run` 启动：

```powershell
cd /d D:\visiable-weld-robot
conda run -n robot-planning-sim python main.py
```

也可以使用 Windows 批处理入口：

```powershell
conda activate robot-planning-sim
cd /d D:\visiable-weld-robot
.\start.bat
```

启动后默认打开主窗口并最大化，默认加载 JAKA A5 Rvbust 仿真模型。

启动后的默认行为：

- 主窗口默认最大化显示，可通过右上角窗口按钮最小化、最大化/还原、关闭。
- 默认加载 `jaka_A5_rvbust` 仿真模型；可在右侧执行控制中切换 `jaka_A5`、`ur5e`、`kuka_iiwa_14` 等模型。
- 后台会尝试建立机器人和相机常驻连接。
- 当机器人连接正常后，系统会自动开启“实机关节同步到仿真”，并同步勾选右侧复选框。
- 如果用户手动取消关节同步，本次启动内不会被健康检查再次自动打开。

## 技术栈

- Python 3.10+
- PySide6：桌面 UI
- MuJoCo：机器人动力学/渲染仿真
- PyVista / PyVistaQt / VTK：点云、STL、轨迹几何显示
- NumPy：轨迹和点云数据处理
- scikit-learn：部分规划/几何逻辑的依赖预留
- scipy：TCP 位姿 IK 中用于姿态求解；缺失时仍可走位置 IK 备用路径
- 厂家 SDK：JAKA 机器人 SDK、VSensor 相机 SDK 等放在 `sdk/`；RVC-M 相机通过 `robot-planning-sim` 环境中的 `PyRVC` 包接入。

依赖声明在 `pyproject.toml`、`requirements.txt` 和 `environment.yml` 中。

## 总体架构

```text
main.py
  -> welding_app.app.main()
      -> QApplication / 全局 QSS / WeldingMainWindow
          -> HardwareController
          -> TopNavigationBar
          -> TaskExecutionPage
              -> WeldTaskPanel
              -> SimulationPanel
                  -> SimulationView / GeometryView
              -> ExecutionControlPanel
              -> BottomMonitorPanel
          -> WorkpieceManagerPage / ProductionReportPage / ParameterSettingsPage
```

主应用代码集中在 `welding_app/`。页面装配在 `welding_app/main_window.py`，硬件会话和状态轮询在 `welding_app/controllers/`，机器人仿真核心在 `welding_app/backend/simulation/`。机器人模型资源在 `assets/`。MoveIt/RViz 风格的独立规划工作台在 `moveit_gui/`，当前主界面不默认进入它。

## 当前功能

- 顶部自定义无边框标题栏：窗口拖动、最小化、最大化/还原、关闭、当前用户弹窗、时间显示。
- 任务执行页：焊缝任务列表、焊缝勾选、工艺号下拉选择、仿真视口、执行控制、底部监控。
- 仿真视口：默认 JAKA A5，支持 UR5e、panda、kuka、go2、spot 等 MuJoCo 模型加载能力。
- 主页面显示切换：任务执行页中间区域提供“仿真 / 点云”切换，点云页复用 `GeometryView` 显示 PCD、STL 和 TCP 轨迹。
- 相机点云叠加：拍照保存 PCD 后勾选「叠加到仿真坐标系」，按采集时刻 TCP + 手眼矩阵转到 MuJoCo 基座系（m）并与机械臂同屏显示；几何页仍显示相机系原始点云。
- 浮层状态：系统状态浮层、TCP/电流/电压遥测浮层。
- 工件管理：支持 PCD 点云导入、STL 模型导入、TCP 轨迹预览和清空场景。
- 设备管理：基于硬件抽象接口显示机器人 IP、相机设备地址/IP，支持连接/断开、机器人上下电/上下使能、相机 SDK 参数下发。
- 底部监控：运行日志、报警信息、IO 状态明细、IO 状态灯。
- 用户信息：通过右上角“当前用户”弹窗展示和编辑基础用户信息。
- 自定义机器人：当前已接入 JAKA A5 模型，可在仿真模型下拉框中加载。
- 硬件接入框架：已建立机器人/相机抽象接口、stub 后端、厂家后端、状态探测和服务层。

## 目录职责

```text
09RobotPlanningSim/
|-- main.py                         应用最外层入口。
|-- start.bat                       Windows 快捷启动脚本。
|-- pyproject.toml                  Python 包、依赖、pytest 配置。
|-- requirements.txt                pip 依赖清单。
|-- environment.yml                 conda 环境配置。
|-- legacy_launcher.py              旧版双入口启动器。
|-- README.md                       当前开发者说明文档。
|-- resources/data/                 CAD 源文件（STEP 等，非运行时扫描）。
|-- resources/stl/                  工件库（STL/PCD + 同主名 welds.json）。
|-- resources/styles/               全局 QSS 样式。
|-- welding_app/                    当前主应用。
|-- moveit_gui/                     独立路径规划工作台。
|-- sdk/                            厂家 SDK、硬件库文件和接入说明。
|-- assets/                         MuJoCo 机器人模型资源。
|   `-- calibration/                手眼矩阵、点云叠加微调（见 calibration/README.md）。
|-- docs/                           额外说明文档。
|-- runtime/                        运行时生成文件、补丁模型、日志。
`-- tests/                          测试和演示验证脚本。
```

## 根目录文件

| 文件 | 作用 | 修改建议 |
| --- | --- | --- |
| `main.py` | 极简入口，调用 `welding_app.app.main()`。 | 一般不改。 |
| `start.bat` | Windows 下激活/启动项目的辅助脚本。 | 环境名或启动命令变化时修改。 |
| `pyproject.toml` | 项目元数据、依赖、包列表、pytest 配置。 | 新增 Python 包或核心依赖时同步维护。 |
| `requirements.txt` | pip 安装依赖列表。 | 和 `pyproject.toml` 保持一致。 |
| `environment.yml` | conda 环境依赖。 | 新增系统级/conda 依赖时维护。 |
| `legacy_launcher.py` | 旧入口，可选择打开主仿真平台或 `moveit_gui`。 | 兼容用途保留，主流程不要依赖它。 |
| `.gitignore` | Git 忽略规则。 | 新增运行产物目录时维护。 |

## `welding_app/` 主应用

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `welding_app/__init__.py` | Python 包标识。 | 让 `welding_app` 可被正常导入。 |
| `welding_app/app.py` | 创建 `QApplication`，加载样式，创建主窗口，默认最大化显示。 | 应用生命周期入口。 |
| `welding_app/config.py` | 项目路径、运行目录、应用名、版本号、默认用户等常量。 | 应用级配置集中管理，避免字符串散落。 |
| `welding_app/main_window.py` | 主窗口装配层，创建各页面/面板，连接页面级信号，处理页面切换和仿真/工件入口事件。 | UI 编排中心，真实硬件会话已下沉到 controller。 |
| `welding_app/pages.py` | 工件管理、生产报表、参数设置、登录页等静态/半静态页面。 | 放非任务执行页的大型页面 UI。 |
| `welding_app/styles.py` | 读取 `resources/styles/dark_industrial.qss`，`apply_app_style()` 应用全局主题。 | 全局样式加载入口。 |

硬件默认配置位于 `welding_app/config.py`：

- `QIYU_ROBOT_BACKEND`：机器人后端 key，默认 `rceshi_jaka`。
- `QIYU_CAMERA_BACKEND`：相机后端 key，默认 `rceshi_vsensor`。
- `QIYU_ROBOT_IP`：机器人控制器 IP。
- `QIYU_CAMERA_DEVICE_INDEX`：相机设备索引。

已注册硬件后端：

| 类型 | key | 作用 | 说明 |
| --- | --- | --- | --- |
| 机器人 | `stub_robot` | 无硬件测试后端 | 用于开发和单元测试。 |
| 机器人 | `rceshi_jaka` | JAKA 真实机器人后端 | 读取 TCP/关节、上下电、上下使能等由 SDK 能力决定。 |
| 相机 | `stub_camera` | 无硬件测试后端 | 生成测试点云，验证 UI 与采集链路。 |
| 相机 | `rceshi_vsensor` | VSensor 结构光相机 | 使用 `sdk/cameras/vsensor/VSensorSDK.py` 和 DLL，采集后直接输出 PCD。 |
| 相机 | `rvc` | RVC-M 双目相机 | 使用 `PyRVC`，连接时初始化 SDK 并打开保护盖；采集后将 ASCII PLY 转为系统统一 PCD；断开或软件退出时关闭保护盖、关闭相机并执行 `SystemShutdown()`。 |

切换第二款相机有两种方式：

```powershell
# 启动前指定默认相机后端
$env:QIYU_CAMERA_BACKEND="rvc"
$env:QIYU_CAMERA_DEVICE_INDEX="0"
conda run -n robot-planning-sim python main.py
```

也可以在「设备管理 > 相机 > 驱动后端」下拉框中选择 `RVC-M 双目相机（PyRVC）` 后点击连接。设备管理页只把后端 key 和设备索引交给 `HardwareController`，实际 SDK 细节由 `backend/hardware/backends/` 内的具体后端处理。

## `welding_app/controllers/` 应用控制器

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `controllers/__init__.py` | Python 包标识。 | 放置跨多个 UI 控件的应用流程控制器。 |
| `controllers/hardware_controller.py` | 管理真实机器人/相机常驻连接、硬件状态心跳、真实 TCP 轮询和相关 UI 状态同步。 | 把硬件会话生命周期从 `main_window.py` 拆出，避免主窗口继续膨胀。 |

## `welding_app/view_models/` UI 状态模型

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `view_models/__init__.py` | Python 包标识。 | 放置 UI 可直接消费的数据模型。 |
| `view_models/system_status.py` | 定义 `SystemStatusViewModel` 和 `SystemStatusItem`。 | 让状态浮层只关心“显示什么”，不关心数据来自哪个 SDK 或硬件后端。 |

## `welding_app/widgets/` UI 组件

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `widgets/__init__.py` | Python 包标识。 | 让 widgets 可被导入。 |
| `top_navigation_bar.py` | 顶部自定义标题栏和导航栏。负责页面切换信号、当前用户入口、窗口控制信号、时间刷新、窗口拖动。 | 无边框窗口的核心交互组件。 |
| `task_execution_page.py` | 任务执行页布局容器，组合左侧焊缝列表、中间仿真、右侧控制、底部监控。 | 页面级布局，不包含具体业务逻辑。 |
| `device_management_page.py` | 设备管理页。通过通用信号管理机器人连接/断开、上电/下电、使能/下使能，以及相机连接/断开和参数下发。 | 页面只依赖抽象接口，便于后续替换机器人或相机 SDK。 |
| `weld_task_panel.py` | 焊缝任务列表。支持焊缝勾选、工艺号下拉、全选、任务选择信号。 | 焊缝选择和工艺绑定入口。 |
| `simulation_panel.py` | 仿真区域容器。组合 `SimulationView`、`GeometryView`、系统状态浮层、TCP 遥测浮层和“仿真/点云”显示切换。 | 主页面中间显示区的统一外壳，负责在机器人仿真和点云几何视图之间切换。 |
| `execution_control_panel.py` | 右侧执行控制。包含开始、暂停、继续、停止、仿真运行、工艺参数、模型加载和复位。 | 操作员执行动作入口。 |
| `camera_capture_worker.py` | 后台相机点云采集 Worker。调用全局相机后端保存 PCD，避免阻塞 UI。 | 相机采集和界面响应解耦。 |
| `parameter_settings_page.py` | 参数设置页。按系统、标定、工件、焊接、安全等分类组织参数卡片。 | 替代旧版参数页，便于后续接入真实配置存储。 |
| `workpiece_manager_page.py` | 工件管理页。扫描 `resources/stl/`，按目录分类显示 STL 工件、列表、卡片和详情预览。 | 工件资源管理入口。 |
| `workpiece_preview_dialog.py` | 工件页内大窗口预览层，复用 `GeometryView`。 | 避免弹出原生窗口，同时减少重复 3D 视图实例。 |
| `workpiece_weld_panel.py` | 工件预览中的焊缝高亮控制条。读取同主名 `*.welds.json` 后支持选择、高亮、下一条和显示全部。 | 焊缝显示逻辑从预览容器中拆出，保持职责清晰。 |
| `stl_thumbnail_worker.py` | 后台 STL 缩略图生成 Worker。 | 缩略图渲染与 UI 滚动解耦，避免卡顿。 |
| `bottom_monitor_panel.py` | 底部监控区域。包含运行日志、报警信息、IO 状态明细和 IO 状态灯。 | 运行过程反馈和设备状态观察入口。 |
| `log_panel.py` | 日志文本控件，按时间和级别追加日志。 | 所有模块输出运行信息的统一 UI 控件。 |
| `icon_utils.py` | SVG 主题色渲染、标题栏 Logo 缩放加载。 | 统一解决深色主题下 SVG 原始颜色不可见的问题。 |
| `user_info_dialog.py` | 当前用户信息弹窗，无原生标题栏，包含用户字段和操作按钮。 | 用户信息从主窗口解耦后的独立组件。 |
| `status_monitor.py` | 状态监控组件，显示机器人、控制器、TCP、程序、报警等状态。 | 当前未作为主视觉重点，可作为后续状态面板复用。 |
| `parameter_panel.py` | 旧版/备用参数页组件，包含项目、工艺、运动控制等 tab。 | 仍可复用其中的参数控件思路。 |

## `welding_app/views/` 视图层

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `views/__init__.py` | Python 包标识。 | 让 views 可被导入。 |
| `views/simulation_view.py` | MuJoCo 仿真视图包装。懒加载 `MuJoCoGLWidget`，加载机器人模型，复位/暂停/运行轨迹预览，提供 TCP 轨迹点，并暴露相机点云叠加/清除接口。 | UI 与 MuJoCo 仿真核心之间的适配层。 |
| `views/geometry_view.py` | PyVista 几何视图。支持 PCD 点云、STL 模型、TCP 轨迹显示、清空场景。 | 工件/轨迹几何可视化入口。 |

## `welding_app/backend/vision/` 视觉与点云叠加

与 Qt、相机 SDK 解耦，数学链与 `3d_reconstruction` 一致。详细说明见 [`docs/点云仿真叠加说明.md`](docs/点云仿真叠加说明.md)。

| 文件 | 作用 |
| --- | --- |
| `math_utils.py` | 齐次矩阵、外旋 XYZ 欧拉角、点集变换 |
| `handeye.py` | 读取 `assets/calibration/EHMatrix.txt`（16 数）或兼容 `HANDEYE` 配置块 |
| `camera_frame_display.py` | 将 VSensor 保存的 RGB/灰度/深度图读取为 Qt 可显示图像 |
| `point_cloud_alignment.py` | `camera_points_to_robot_base`、`camera_points_to_mujoco_sim` |
| `overlay_config.py` | `assets/calibration/point_cloud_overlay.json` 读写 |
| `point_cloud_overlay.py` | **`transform_capture_to_mujoco_sim`**：UI 一站式入口 |
| `__init__.py` | 对外导出上述 API |

**坐标链（点云叠加）**

```text
P_C  →[可选 camera_flip]→  P_C'
P_B  = T_B_E(raw TCP, deg) @ T_E_C @ P_C'     # SDK 基座, mm
P_sim = P_B/1000  →[可选 sim_from_base / flip / offset]→  MuJoCo 显示 (m)
```

**不要用于点云的量**：`tcp_calib.json`、`jaka_tcp_vendor_axes_fix`（仅 TCP→`attachment_site` 同步）。

**仿真显示**（`robot_demo_pyside6.py`）：默认 OpenGL/VBO 点绘制，GPU 模式下尽量全量显示；后台坐标转换；有叠加时关闭地面反射；自动对准点云视距（≥1.8 m）。

## `welding_app/io/` 数据读写

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `io/__init__.py` | Python 包标识。 | 让 io 可被导入。 |
| `io/pcd.py` | PCD 点云解析。支持 ascii/binary，读取 xyz/rgb，并对超大点云抽样。 | 工件点云导入的基础能力。 |
| `io/stl_catalog.py` | STL/PCD 工件目录扫描、分类树构建、缩略图缓存路径和 STL 离屏渲染。 | 工件管理页的数据入口，UI 不直接遍历文件系统细节。 |
| `io/welds_catalog.py` | 读取与工件同主名的 `*.welds.json`，解析焊缝折线、长度和显示标签。 | 焊缝 sidecar 数据入口，避免 UI 直接解析 JSON。 |
| `io/workpiece_geometry.py` | 根据工件类型将 STL 或 PCD 加载到 `GeometryView`。 | 工件几何加载的统一适配层。 |

## `welding_app/backend/simulation/` 仿真核心

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `backend/__init__.py` | Python 包标识。 | 后端包入口。 |
| `backend/simulation/__init__.py` | Python 包标识。 | 仿真包入口。 |
| `robot_demo_pyside6.py` | PySide6 版 MuJoCo 仿真主实现。包含 `MuJoCoGLWidget`、规划线程、障碍物弹窗、拖拽 IK、路径执行等。 | 当前主界面实际嵌入的 MuJoCo GL 组件来自这里。 |
| `interactive_arm_demo.py` | 更底层的交互式机械臂 demo。定义可用模型、控制状态、场景逻辑、GLFW 运行入口。 | 机器人模型配置和核心控制逻辑的重要来源。 |
| `weld_path_runtime.py` | 焊缝路径仿真的运行参数，例如焊缝采样间距、最大采样点、接近/退离距离、TCP 间隙。 | 集中管理路径规划魔法数字，后续接 UI 参数时从这里向上扩展。 |
| `weld_motion_plan.py` | 从焊缝折线生成“拍照位姿 → 接近点 → 焊缝采样点 → 退离点”的笛卡尔路点骨架，并提供焊缝切向计算。 | 只负责路点几何，不直接调用 MuJoCo 或 IK。 |
| `weld_pose.py` | 根据焊缝切向、两面法向/角平分方向和前进角生成焊枪姿态候选，并计算 TCP 与焊缝的间隙偏移。 | 焊接姿态算法集中在这里，避免散落在 UI 或 GL widget。 |
| `weld_point_cloud_geometry.py` | 从当前仿真坐标点云中截取焊缝附近 ROI，拟合两块局部板面，并生成点云驱动的 `WeldPoseGuide`。 | 用现场点云修正/替代 CAD sidecar 法向，让焊枪姿态更贴近真实工件。 |
| `weld_preview_pose_source.py` | 为一次“仿真运行”选择焊接姿态来源：优先当前点云 ROI，失败时回退 `.welds.json` 姿态。 | 把姿态来源决策从主窗口中拆出，避免 UI 直接堆算法。 |
| `weld_joint_planner.py` | 连接两个关节状态：优先直线插值，直线路径碰撞时调用 RRT-Connect。 | 路径连接策略层，屏蔽底层 RRT 参数。 |
| `path_planner.py` | RRT-Connect 路径规划实现及规划结果结构。 | 纯关节空间搜索算法，不依赖 UI。 |
| `weld_collision_filter.py` | MuJoCo contact body pair 的归一化和运动链碰撞过滤。 | 避免路径规划把初始已有接触、非机器人接触误判为阻塞。 |
| `weld_path_preview.py` | 焊缝折线重采样工具。 | 控制仿真焊接段点数，避免过密点导致 UI 卡顿。 |
| `workpiece_weld_overlay.py` | 将工件本地焊缝点/法向转换到仿真坐标系，并生成焊缝显示线和姿态 guide。 | 配准工件、焊缝任务、仿真路径之间的坐标桥。 |
| `workpiece_pose_runtime.py` | 将配准 JSON 的工件位姿注入 MuJoCo XML，并计算运行时工件变换矩阵。 | 配准工件显示和焊缝坐标转换的基础。 |
| `tcp_sync/site_ik.py` | MuJoCo site 的位置 IK 和位姿 IK。 | 焊缝路径执行时让 `tool_tcp_site` 追踪目标 TCP 位姿。 |
| `line_overlay_gl.py` | OpenGL 焊缝线叠加绘制。 | 在 MuJoCo 视口中显示勾选焊缝或焊缝采样线。 |
| `point_cloud_gl.py` | OpenGL 点云叠加绘制。 | 在 MuJoCo 视口中高效显示相机点云。 |
| `collision_manager.py` | 障碍物数据结构和碰撞场景管理。 | 路径规划和避障功能基础。 |
| `scene_floor_runtime.py` | 运行时给 MuJoCo XML 注入地面资源，输出 patched model。 | 保证不同模型加载时拥有统一地面显示。 |
| `scene_floor.py` | 与 `scene_floor_runtime.py` 类似的地面注入工具。 | 可作为离线处理或历史兼容脚本。 |
| `dependency_manager.py` | 依赖检测和安装辅助。 | demo 独立运行时的环境自检工具。 |
| `demo_controller.py` | 自动演示流程控制。 | 演示机器人切换、轨迹、障碍物、规划等流程。 |

### 焊缝路径规划链路

当前主界面的“仿真运行”只在左侧焊缝任务列表勾选焊缝后执行。最小执行链路如下：

```text
WeldingMainWindow._run_simulation_preview()
  -> resolve_weld_preview_pose_guide()
      -> analyze_weld_geometry_from_point_cloud()
          # 当前点云存在时：焊缝附近 ROI -> 两面拟合 -> WeldPoseGuide
          # 点云不足/拟合失败时：回退 .welds.json 中的法向/角平分姿态
  -> SimulationView.run_weld_line_preview()
      -> MuJoCoGLWidget.run_weld_line_preview()
          -> build_weld_motion_waypoints()       # 生成接近/焊接/退离路点
          -> iter_adaptive_weld_rotmat_candidates() / solve_site_pose_ik()
                                                 # 姿态候选 -> TCP 位姿 IK
          -> _weld_pose_state_is_acceptable()     # 每个候选做 MuJoCo 碰撞筛选
          -> plan_joint_connection()             # 连接拍照位姿、接近点、退离点、回拍照位姿
          -> _check_joint_path_collision()        # MuJoCo 碰撞抽检
          -> core.path_scenario.set_path()        # 交给 MuJoCo 控制循环播放
```

数据坐标约定：

- `.welds.json` 中焊缝点和面法向属于 STL/CAD 本地坐标。
- `workpiece_weld_overlay.py` 根据配准工件位姿把焊缝点、面法向转换到 MuJoCo 仿真坐标。
- 若仿真中已有相机点云叠加，“仿真运行”会优先使用当前点云在焊缝附近的局部两面拟合结果；这一步使用的是已转换到仿真/机器人基坐标系的点云。
- 路径规划内部使用米（m），UI 和日志显示常转为毫米（mm）。
- IK 追踪的是 MuJoCo 模型中的 `tool_tcp_site`，不是第六轴法兰中心；如果 TCP 偏差，需要优先检查模型 site 和真实 TCP 标定的对应关系。

路径规划职责边界：

- 调整焊缝采样、接近/退离点：优先改 `weld_motion_plan.py`。
- 调整焊枪姿态、前进角、角平分方向：优先改 `weld_pose.py`。
- 调整点云 ROI 半径、两面拟合、点云驱动姿态：优先改 `weld_point_cloud_geometry.py` 和 `weld_preview_pose_source.py`。
- 调整关节空间避障、RRT 参数：优先改 `weld_joint_planner.py` 或 `path_planner.py`。
- 调整 MuJoCo 碰撞过滤、忽略初始接触：优先看 `robot_demo_pyside6.py` 中 `_make_joint_collision_fn()` 和 `weld_collision_filter.py`。
- 调整焊缝/工件坐标转换：优先改 `workpiece_weld_overlay.py` 和 `workpiece_pose_runtime.py`。

## `moveit_gui/` 独立规划工作台

这部分是另一个较独立的 RViz/MoveIt 风格工作台，当前主软件不默认进入，但仍保留为规划能力参考。

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `moveit_gui/__init__.py` | Python 包标识。 | 让 moveit_gui 可被导入。 |
| `moveit_gui/main.py` | 独立工作台入口，检查 PyVista/VTK 依赖并启动窗口。 | 单独调试规划工作台时使用。 |
| `moveit_gui/main_window.py` | 工作台主窗口。包含关节控制、IK、路点、规划、执行、浮动工具栏。 | 路径规划 GUI 原型。 |
| `moveit_gui/rviz_viewport.py` | RViz 风格 3D 视口，渲染 MuJoCo 几何、轨迹、末端标记和拖拽 IK。 | 复杂 3D 交互参考实现。 |
| `moveit_gui/kinematics.py` | 正运动学、IK、碰撞检查、射线/平面交点等工具。 | 路径规划和拖拽交互的数学基础。 |
| `moveit_gui/planners.py` | RRT、RRTConnect、PRM、RRTStar 等规划算法。 | 多算法规划参考。 |
| `moveit_gui/model_loader.py` | 构建 MuJoCo 模型。 | 独立工作台的模型加载入口。 |
| `moveit_gui/paths.py` | 默认模型 XML 路径解析。 | 避免路径硬编码散落。 |

## `resources/` 样式资源

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `resources/styles/dark_industrial.qss` | 全局 QSS。定义主窗口、导航、按钮、表格、浮层、底部监控、弹窗等视觉样式。 | UI 视觉统一入口。新增控件优先通过 objectName 在这里加样式。 |
| `resources/icons/` | SVG/PNG 图标资源。 | 顶部导航、窗口控制、执行按钮和标题栏 Logo 的素材目录。 |
| `resources/stl/` | 工件 STL/PCD 示例库，可放同主名 `*.welds.json`。 | 工件管理页默认扫描目录，可按子目录组织分类和焊缝高亮数据。 |
| `resources/data/` | STEP 等 CAD 源文件。 | 只作离线转换来源，应用运行时不自动扫描。 |

## `welding_app/vtk_support.py`

集中处理 VTK/PyVista 输出窗口静默配置，避免 VTK 在工控界面中弹出原生错误窗口。

## `assets/` 机器人模型资源

`assets/` 存放 MuJoCo Menagerie 风格机器人模型。每个机器人目录通常包含：

- `scene.xml`：场景壳，引用机器人本体 XML，并配置灯光/相机/地面。
- 主体 XML：例如 `ur5e.xml`、`panda.xml`、`iiwa14.xml`、`go2.xml`、`spot.xml`。
- `assets/` 子目录：OBJ/STL 网格资源。
- `README.md` / `LICENSE` / `CHANGELOG.md`：模型来源说明、许可证和变更记录。
- `*.png`：机器人预览图。
- `_patched_go2_floor.xml`、`_sim_with_obstacles.xml`：补丁或测试生成模型，不建议作为原始主文件编辑。

主要模型：

| 目录 | 主文件 | 说明 |
| --- | --- | --- |
| `assets/jaka_A5_rvbust/` | `scene.xml` | JAKA A5 Rvbust 六轴机械臂，当前默认加载模型。 |
| `assets/universal_robots_ur5e/` | `ur5e.xml` | UR5e 六轴机械臂，可在执行控制面板中切换加载。 |
| `assets/franka_emika_panda/` | `panda.xml` / `panda_nohand.xml` / `hand.xml` | Franka Panda 七轴机械臂和夹爪。 |
| `assets/kuka_iiwa_14/` | `iiwa14.xml` | KUKA LBR iiwa 14 七轴机械臂。 |
| `assets/unitree_go2/` | `scene.xml` / `go2.xml` | Unitree Go2 四足机器人。 |
| `assets/boston_dynamics_spot/` | `scene.xml` / `spot.xml` / `spot_arm.xml` | Spot 四足机器人及带机械臂版本。 |

新增机器人模型时，通常需要：

1. 在 `assets/` 下新增模型目录。
2. 放入 MuJoCo XML 和 mesh 资源。
3. 在 `welding_app/backend/simulation/interactive_arm_demo.py` 的 `AVAILABLE_MODELS` 中新增配置。
4. 主界面“仿真模型”下拉框会自动读取 `AVAILABLE_MODELS`，无需再单独维护一份模型 key 列表。

## `docs/` 文档

| 文件 | 作用 |
| --- | --- |
| `docs/README.md` | 交互式 MuJoCo 机械臂仿真演示说明。 |
| `docs/自动演示功能说明.md` | 自动演示流程说明。 |
| `docs/自定义机械臂模型配置指南.md` | 自定义机械臂模型配置说明。 |
| `docs/仿真模型导入指南.md` | 说明 STEP/STL/PCD 工件导入，以及自定义 MuJoCo 机器人模型接入流程。 |
| `docs/点云仿真叠加说明.md` | 相机点云叠加坐标链、配置文件、与 `3d_reconstruction` 对照、常见问题。 |

## `tests/` 测试和验证

| 文件 | 作用 | 意义 |
| --- | --- | --- |
| `tests/test_demo_logic.py` | 用 mock 对象验证 demo controller 和仿真流程逻辑。 | 避免部分演示逻辑改动后断裂。 |
| `tests/test_point_cloud_alignment.py` | 手眼读取、基座/仿真变换、overlay 配置、采集管线。 | 点云坐标链回归。 |
| `tests/test_hardware_factory.py` 等 | 硬件工厂、状态探测、运行时。 | 硬件抽象层回归。 |
| `tests/test_rvc_camera_backend.py` | RVC 相机后端的连接、采集转 PCD、关闭保护盖和 SDK shutdown 测试。 | 防止第二相机接入后生命周期清理退化。 |

运行测试：

```powershell
cd /d D:\visiable-weld-robot
pytest
```

## `runtime/` 运行时目录

`runtime/` 用于存放程序运行期间生成的内容：

- `runtime/patched_models/`：注入地面或障碍物后的临时 MuJoCo XML。
- `runtime/logs/`：运行日志。
- `runtime/legacy_generated_assets/`：旧脚本生成资源。
- `runtime/pycache/`：运行缓存。

这些内容属于运行产物，不应作为核心源码维护。

## 常见修改入口

| 需求 | 优先修改文件 |
| --- | --- |
| 改软件名、版本号、默认用户 | `welding_app/config.py` |
| 改顶部导航、窗口控制按钮、时间显示 | `widgets/top_navigation_bar.py` |
| 改主窗口页面结构和信号连接 | `welding_app/main_window.py` |
| 改设备管理、相机参数、机器人上下电/使能入口 | `widgets/device_management_page.py`、`controllers/hardware_controller.py`、`backend/hardware/base.py` |
| 改焊缝列表、勾选、工艺下拉 | `widgets/weld_task_panel.py` |
| 改执行控制按钮/工艺参数 | `widgets/execution_control_panel.py` |
| 改仿真视口浮层 | `widgets/simulation_panel.py` |
| 改主页面“仿真/点云”显示切换 | `widgets/simulation_panel.py`、`resources/styles/dark_industrial.qss` |
| 改底部日志/报警/IO 状态 | `widgets/bottom_monitor_panel.py`、`widgets/log_panel.py` |
| 改全局视觉样式 | `resources/styles/dark_industrial.qss` |
| 改点云读取 | `welding_app/io/pcd.py` |
| 改手眼/点云坐标数学 | `backend/vision/point_cloud_alignment.py`、`point_cloud_overlay.py` |
| 改叠加微调 JSON | `assets/calibration/point_cloud_overlay.json` |
| 改叠加 UI 流程 | `main_window.py`、`controllers/hardware_controller.py`（`capture_tcp_pose_mm_deg`） |
| 改仿真点云绘制/反射 | `backend/simulation/robot_demo_pyside6.py` |
| 改 STL/点云/轨迹显示 | `views/geometry_view.py` |
| 改 TCP 同步（非点云） | `backend/simulation/tcp_sync/`、`tcp_calib.json` |
| 改 MuJoCo 模型加载/仿真控制 | `views/simulation_view.py`、`backend/simulation/robot_demo_pyside6.py` |
| 新增机器人模型 | `assets/`、`backend/simulation/interactive_arm_demo.py` |

## 开发规范建议

- UI 组件尽量放在 `welding_app/widgets/`，页面级组合放在 `pages.py` 或独立 page 文件。
- 主窗口 `main_window.py` 只做装配、页面切换和信号连接，避免堆具体表单或复杂控件。
- 应用名、版本、默认用户、路径等放在 `config.py`。
- 视觉样式集中写到 `dark_industrial.qss`，组件通过 `setObjectName()` 暴露样式锚点。
- 大型业务能力放到 `backend/` 或单独 service/model 层，不要直接塞进 QWidget。
- 新增 UI 后至少运行 `python -m py_compile`，核心流程变更后运行 `pytest`。

## 当前注意事项

- 项目目前重点是 UI 和仿真工作流，真实 PLC、焊机、相机、数据库接口尚未接入。
- STEP 模型不能直接导入。工件建议先转 STL，再通过工件管理页导入；机器人模型需要整理为 MuJoCo MJCF/XML，详见 `docs/仿真模型导入指南.md`。
- MuJoCo 机器人模型需要 MJCF/XML，不是普通 CAD 文件。
- `runtime/`、`__pycache__/`、日志和临时生成文件不要提交到 Git。
- `legacy_launcher.py` 和 `moveit_gui/` 是兼容/原型模块，主软件入口仍是 `python main.py`。

