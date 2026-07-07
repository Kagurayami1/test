# 交互式 MuJoCo 机械臂仿真演示

本项目展示了一个基于 MuJoCo 的三关节机械臂仿真系统，集成自动依赖检测、
三维渲染、交互控制面板以及两套预设动作场景（轨迹演示、抓取演示）。

## 功能亮点

- 自动依赖管理：首次运行会检测 `numpy`、`mujoco`、`glfw`、`PyOpenGL` 等
  关键包并自动安装兼容版本。
- 物理真实：MuJoCo 求解器 + PD 控制器，提供稳定动力学仿真。
- 可视化与交互：GLFW + OpenGL 图形界面，支持按钮/滑块/键盘控制。
- 预设场景：
  - **轨迹演示**：沿周期空间轨迹运行，速度可调。
  - **抓取演示**：模拟抓取与搬运动作的关键帧序列。
- 参数面板：实时显示关节角度、速度、扭矩与帧率。
- 帧率保障：默认开启 VSync，可在普通 PC 上稳定保持 30 fps 以上。

## 运行环境

- 操作系统：Windows 10/11、Linux、macOS（需支持 OpenGL）
- Python：3.10 及以上版本
- GPU：集显即可，但需兼容 OpenGL 3.3+

```bash
# 默认加载三关节 Demo 模型
python interactive_arm_demo.py

# 下载并运行官方 UR5e 模型
python interactive_arm_demo.py --model ur5e
```

首 run 若缺依赖，脚本会自动安装。安装期间需要网络访问 PyPI。

若在无图形界面或 CI 环境，可执行自检：

```bash
python interactive_arm_demo.py --headless-test
python interactive_arm_demo.py --model ur5e --headless-test
```

## 界面与操作说明

| 交互方式 | 描述 |
| --- | --- |
| 鼠标左键拖拽 | 旋转视角 |
| 鼠标右键拖拽 | 缩放镜头 |
| 鼠标中键拖拽 | 平移视角 |
| 1/2/3/4/5/6 | 顺/逆方向微调各关节角度 |
| F1/F2/F3 | 切换至手动 / 轨迹 / 抓取场景 |
| Space | 暂停/继续仿真 |
| R | 重置仿真状态 |
| +/- 键或速度滑块 | 调整动作速度倍率 |

右侧控制面板展示当前场景描述、速度倍率以及关节数据，并包含场景切换按钮与速度滑块。

## 项目结构

```
MujucoTest/
├─ assets/
│  └─ universal_robots_ur5e/ 等  # Menagerie 机械臂 MJCF
├─ docs/
│  └─ 自定义机械臂模型配置指南.md  # 如何接入你自己的机械臂模型
├─ dependency_manager.py    # 依赖检测与安装逻辑
├─ interactive_arm_demo.py  # 主程序（GUI + 仿真）
└─ README.md                # 使用说明
```

## 自定义模型接入

如果你希望接入自己的机械臂 MJCF/XML（包含 mesh/贴图资源），请阅读：

- `docs/自定义机械臂模型配置指南.md`

## QML 界面重构参考

后续主界面 QML 重构以 `cankao/` 为版面、交互和视觉参考；控件命名、模块边界、字段映射先参考：

- `AGENTS.md`
- `docs/index.md`
- `docs/界面参考字典.md`

## 扩展建议

- 增加逆运动学或轨迹规划算法，支持用户输入末端位置。
- 扩展机械臂结构（更多关节/夹爪），并引入碰撞检测与抓取判定。
- 将关节控制与传感器数据通过网络接口暴露，便于与上层控制系统联动。

## 常见问题

1. **MuJoCo 找不到 GPU 驱动**：更新显卡驱动或确保安装 OpenGL 支持包。
2. **pip 安装失败**：可手动先 `pip install --upgrade pip setuptools wheel`，再运行脚本。
3. **窗口无响应或帧率低**：尝试减少窗口尺寸、关闭后台任务或升级显卡驱动。

祝使用愉快！
