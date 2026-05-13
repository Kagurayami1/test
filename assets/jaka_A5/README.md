# JAKA A5 模型说明

该目录存放 JAKA A5 机器人模型资源。原始输入为 `robot.urdf` 和 7 个 STL 网格，当前已整理出可被 MuJoCo 主仿真加载的 MJCF。

## 文件结构

```text
jaka_A5/
|-- robot.urdf
|-- jaka_a5.xml
|-- scene.xml
`-- assets/
    |-- base_link.stl
    |-- Link_1.stl
    |-- Link_2.stl
    |-- Link_3.stl
    |-- Link_4.stl
    |-- Link_5.stl
    `-- Link_6.stl
```

## 当前状态

- `robot.urdf`：原始机器人描述，保留作为参数来源。
- `jaka_a5.xml`：根据 URDF 的 link、joint、inertial 和 mesh 信息整理出的 MuJoCo MJCF。
- `scene.xml`：场景壳，包含地面、灯光、相机统计范围，并 include `jaka_a5.xml`。
- 所有 STL 都低于 MuJoCo 单文件 20 万面限制，当前无需减面。
- 模型已注册为 `jaka_A5`，主界面“仿真模型”下拉框会自动显示。

## 注意事项

- 当前执行器使用 MuJoCo `<position>`，主程序通过目标关节角控制。
- 碰撞体先使用简化 capsule/box，视觉 mesh 使用原始 STL。
- 若后续发现运动方向与真实 JAKA A5 不一致，应优先核对 URDF 中每个 joint 的 `origin rpy` 和 `axis` 与 MuJoCo body frame 的对应关系。
