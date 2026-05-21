# JAKA A5 (Rvbust Link_6) 模型说明

本目录与 `jaka_A5/` **运动学一致**（`jaka_a5_rvbust.xml`、`scene.xml`、`tcp_calib.json`、Link_1–5 及 base 的 STL），仅 **末端连杆网格** 使用 Rvbust 导出的 `assets/Link_6.stl`。

## 与 jaka_A5 的差异

| 文件 | 说明 |
| --- | --- |
| `assets/Link_6.stl` | Rvbust 版第六轴 mesh，其余 STL 与 `jaka_A5/assets/` 相同 |
| `jaka_a5_rvbust.xml` | `Link_6` 视觉 mesh 附加 `quat="0 1 0 0"`（绕 X 转 180°，对 XY 平面翻转），与实机装配一致 |

## 仿真注册

- 模型 key：`jaka_A5_rvbust`
- 运动学、关节零点、执行器与 `jaka_A5` 相同，实机关节角可直接同步。

## 验证

```powershell
conda activate qiyu
cd D:\qiyu\09RobotPlanningSim
python -c "import mujoco; mujoco.MjModel.from_xml_path(r'assets\jaka_A5_rvbust\scene.xml'); print('OK')"
```
