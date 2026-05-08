# 09RobotPlanningSim

工业机器人焊接执行控制软件。项目基于 PySide6，集成 MuJoCo 机器人仿真、点云 / STL / TCP 轨迹显示能力，并按独立项目结构组织。

## 主界面预览

![主窗口界面](welding_app/ui_show/main_windows.png)

## 当前功能

- 任务执行主界面：顶部导航、焊缝任务列表、3D 机器人仿真区、右侧执行控制、底部运行日志与 IO 状态监控。
- 机器人仿真：默认加载 UR5e，保留 panda、kuka、go2、spot 等模型加载能力。
- 工件管理：支持 PCD 点云导入、STL 模型导入、TCP / 焊缝轨迹显示和清空视图。
- 工艺参数：起弧电流、起弧电压、焊接速度、摆焊频率等界面控件。
- 监控信息：机器人、焊机、全局相机、局部相机、清枪装置、气动保护盖等状态展示。
- 静态页面：工件管理、用户管理、生产报表、参数设置、登录页 UI 雏形。

## 目录结构

```text
09RobotPlanningSim/
|-- main.py
|-- start.bat
|-- pyproject.toml
|-- requirements.txt
|-- environment.yml
|-- README.md
|-- resources/
|   `-- styles/
|       `-- dark_industrial.qss
|-- welding_app/
|   |-- app.py
|   |-- main_window.py
|   |-- pages.py
|   |-- styles.py
|   |-- ui_show/
|   |-- backend/
|   |   `-- simulation/
|   |-- io/
|   |-- views/
|   `-- widgets/
|-- moveit_gui/
|-- assets/
|-- docs/
|-- runtime/
`-- tests/
```

## 运行方式

```powershell
conda activate qiyu
cd /d D:\qiyu\09RobotPlanningSim
python main.py
```

也可以使用批处理入口：

```powershell
conda activate qiyu
cd /d D:\qiyu\09RobotPlanningSim
.\start.bat
```

## 说明

- 当前重点是 UI 和可视化工作流，真实设备接口、数据库、PLC/IO、焊机和相机接口后续按实际协议接入。
- `runtime/`、`__pycache__/`、日志和临时文件不进入 Git。
- `legacy_launcher.py` 仅作为旧版双入口兼容启动器保留。
