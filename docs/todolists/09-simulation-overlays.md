# Todo：仿真视口浮层

- ID：E04
- 状态：`[x]`
- 依赖：E03、C06
- 旧项目：`SystemStatusOverlay.qml`、播放浮层、`ViewCube.qml`、`TcpTelemetryOverlay.qml`
- 当前草稿：`REMAKE/taskexecutionpage.ui` 中四类 overlay

交付：系统状态、播放/暂停、速度滑条、方向轴、FPS 诊断和 TCP/电气遥测浮层。

建议文件：`pages/task/overlays/` 下每类独立 Widget/Model。

验收：

- [x] 浮层始终位于原生视口之上且命中测试正确。
- [x] 播放/暂停是一个状态按钮。
- [x] 滑条拖动与释放后的数值位置、宽度和旧基准一致。
- [x] 方向轴跟随相机方向。
- [x] FPS 仅基于成功渲染帧按 1 秒窗口采样；页面停用时显示 `--`，且浮层不阻断视口命中。
- [x] 未接线的步退/步进明确显示未接入，不伪造成功。
