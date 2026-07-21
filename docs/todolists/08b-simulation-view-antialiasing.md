# Todo：仿真视口抗锯齿

- ID：E03B
- 状态：`[x]`
- 依赖：E03
- 范围：只增强 `SimulationViewport` 的 MuJoCo 三维底图，不改变 E04 QWidget 浮层、模型 XML 或其他 OpenGL/VTK 页面。

## 方案权衡

| 方案 | 当前链路中的优点 | 当前链路中的代价 | 结论 |
| --- | --- | --- | --- |
| MSAA | 在几何光栅化阶段处理轮廓；可直接使用 `QOpenGLWidget` 多采样 FBO；Qt 自动 resolve；不处理也不模糊 QWidget 浮层。 | 增加颜色/深度采样带宽和显存占用；不解决阴影贴图或纹理自身的锯齿。 | 采用，默认 4×。 |
| FXAA | 单次屏幕空间后处理，GPU 成本通常较低。 | 当前 MuJoCo 直接绘制到 Qt FBO，需新增可采样的离屏纹理和全屏 shader；容易软化机器人细节与文字，收益不值得改造渲染链。 | 不采用。 |
| SMAA | 比 FXAA 更能保留细节，边缘质量通常更稳定。 | 标准实现需要边缘检测、混合权重、邻域混合多通道及 area/search 查找纹理；会新增多个 FBO、shader 和资产生命周期。 | 不采用。 |

## 实施决策

- `SimulationViewport` 构造时读取 `NEWVISI_SIMULATION_MSAA_SAMPLES`，只接受 `0`、`2`、`4`、`8`；未设置或非法值回退为 `4`。
- 采样数只在 OpenGL context 创建前应用，不提供运行中切换，避免为调画质重建持久视口。
- 只对该 `QOpenGLWidget` 调用 `setFormat()`，不修改应用全局格式，避免提前约束后续 W04 VTK 视口。
- `paintGL()` 在 Qt 当前 FBO 上读取 `GL_SAMPLE_BUFFERS/GL_SAMPLES`，发布请求值和实际值；驱动降级时记录 `WARN`，但不让仿真页面失败。
- 实际存在多采样缓冲时，在 MuJoCo 绘制前启用 `GL_MULTISAMPLE`；Qt 负责把多采样 FBO resolve 后再与 E04 浮层组合。

## 验收

- [x] 默认请求 4× MSAA，支持启动时配置 0×、2×、4×、8×。
- [x] 原生 Windows 验证 0×请求得到 0×实际采样，4×请求得到 4×实际采样。
- [x] 4× MSAA 下真实 MuJoCo 帧、E04 浮层和 50 次页面生命周期切换均正常。
- [x] 不引入 FXAA/SMAA 后处理 FBO、shader 或查找纹理。
- [x] Debug/Release 编译无警告，既有页面与共享测试无回归。

## 验证证据

- Debug/Release offscreen `simulation-viewport`：9 passed、0 failed、1 skipped；跳过项是原生 Windows OpenGL 集成用例。
- Release 原生 Windows `simulation-viewport`：10 passed、0 failed、0 skipped，包含实际 0×/4× 采样、真实帧和 50 次切页断言。
- Release offscreen/原生 Windows `simulation-overlays`：均为 9 passed、0 failed、0 skipped。
- `1440x900` A/B 截图：`REMAKE/build/Task8_Release/screenshots-e03b-msaa0/` 与 `screenshots-e03b-msaa4/`；4× 版本的机器人轮廓和地面斜线更平滑，Widget 浮层文字未被后处理。

已知边界：MSAA 不负责 MuJoCo 阴影贴图、反射采样或纹理过滤；若后续仍有明显阴影闪烁，应单独评估模型视觉质量参数，不在本 Todo 叠加 FXAA/SMAA。
