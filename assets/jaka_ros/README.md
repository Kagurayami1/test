# JAKA ROS 官方模型

本目录来源于：

`D:\Qiyu\motion_planning\src\jaka_description`

## 文件

- `urdf/jaka_a5.urdf`：原始官方 URDF，未修改。
- `meshes/`：原始官方 STL 网格，未修改。
- `jaka_ros.xml`：按官方 URDF 坐标链转换的 MuJoCo 模型。
- `scene.xml`：供本项目加载的 MuJoCo 场景入口。

## 转换原则

- 关节 `origin xyz/rpy`、`axis`、`limit` 均来自官方 URDF。
- 不使用现有 `jaka_A5_rvbust` 模型中的 Link_6 视觉翻转。
- `J6 -> tool_link` 保留官方固定变换：
  `xyz="0 0 -0.037" rpy="0 0 3.423967"`。
- `tool_link -> tcp_link` 保留官方固定变换：
  `xyz="0 0 0.189" rpy="0 0 0"`。
- `tool_tcp_site` 与 `attachment_site` 均定义在官方 `tcp_link` 原点。

模型注册键为 `jaka_ros`，当前不会替换系统默认模型。
