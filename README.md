# 09RobotPlanningSim

`09RobotPlanningSim` 是一个独立的工业机器人焊接可视化与仿真项目。当前主入口基于 PySide6，整合了 03 的 MuJoCo 机器人仿真能力，并预留 02 路径规划工作台作为兼容模块。

## 功能概览

- 工业机器人焊接软件主界面，基于 `QMainWindow`。
- 左侧焊接任务树。
- 中间 3D 工作区：
  - MuJoCo 机器人仿真视图。
  - 点云 / STL / TCP 轨迹工程几何视图。
- 右侧项目、工艺、运动参数面板。
- 底部日志窗口和常驻状态监控。
- 深色工业风 UI。
- 支持 PCD 点云、STL 模型、TCP 轨迹显示。
- 鼠标旋转、缩放、平移 3D 视图。

## 目录结构

```text
09RobotPlanningSim/
|-- main.py                         # 当前主入口：焊接软件主界面
|-- start.bat                       # Windows 启动脚本
|-- pyproject.toml                  # 独立 Python 项目配置
|-- requirements.txt                # pip 依赖清单
|-- environment.yml                 # conda 环境配置
|-- README.md                       # 项目说明
|-- .gitignore                      # 忽略缓存和运行时产物
|-- welding_app/                    # 焊接软件主应用包
|   |-- app.py                      # QApplication 创建和全局初始化
|   |-- config.py                   # 项目路径和运行时目录配置
|   |-- main_window.py              # QMainWindow 主框架
|   |-- styles.py                   # 深色工业风 QSS
|   |-- backend/
|   |   `-- simulation/             # 03 MuJoCo 仿真后端
|   |       |-- robot_demo_pyside6.py
|   |       |-- interactive_arm_demo.py
|   |       |-- demo_controller.py
|   |       |-- path_planner.py
|   |       |-- collision_manager.py
|   |       |-- scene_floor_runtime.py
|   |       `-- dependency_manager.py
|   |-- io/
|   |   `-- pcd.py                  # PCD 点云读取
|   |-- views/
|   |   |-- simulation_view.py      # MuJoCo 仿真视图封装
|   |   `-- geometry_view.py        # 点云、STL、TCP 轨迹显示
|   `-- widgets/
|       |-- task_tree.py            # 左侧任务树
|       |-- parameter_panel.py      # 右侧参数面板
|       |-- log_panel.py            # 底部日志窗口
|       `-- status_monitor.py       # 底部常驻状态监控
|-- moveit_gui/                     # 02 路径规划工作台兼容模块
|-- assets/                         # 项目自带机器人模型资源
|-- docs/                           # 项目文档
|-- runtime/                        # 运行时缓存、补丁 XML、日志等生成物
|-- tests/                          # 测试和验证脚本
`-- legacy_launcher.py              # 旧版双入口兼容启动器
```

## 运行

推荐使用顶层已创建的 `qiyu` Conda 环境：

```powershell
conda activate qiyu
cd /d D:\qiyu\09RobotPlanningSim
python main.py
```

Windows 批处理入口：

```powershell
conda activate qiyu
cd /d D:\qiyu\09RobotPlanningSim
.\start.bat
```

## 模块化约定

- `welding_app/` 是主应用层，只负责 UI、业务编排和用户交互。
- `welding_app/backend/simulation/` 放 MuJoCo 仿真、轨迹演示、碰撞检测、路径规划等后端逻辑。
- `welding_app/views/` 放 3D 可视化视图。
- `welding_app/widgets/` 放可复用 UI 组件。
- `welding_app/io/` 放文件读写和格式解析。
- `assets/` 只放静态模型资源，不写入运行生成文件。
- `runtime/` 只放运行时缓存、补丁 XML、日志等生成物，已加入 `.gitignore`。
- 根目录只保留入口、配置、文档、资源和兼容启动器，后续新增功能应优先放入包内子模块。

## 说明

当前主线入口是 `python main.py`。`legacy_launcher.py` 仅用于需要打开旧版综合仿真平台或 02 路径规划工作台时使用。
