# 第三方机器人 / 相机 SDK 放置说明

本目录与 `welding_app.config.SDK_ROOT` 对应。**二进制**（`.dll` / `.pyd` / `.so`）由 `.gitignore` 忽略，不提交仓库；**Python 封装**（如已随项目拷贝的 `VSensorSDK.py`）可正常纳入版本控制。

## 与 `3d_reconstruction` 对齐的第一套资源（rceshi）

从多视角重建项目 `3d_reconstruction/rceshi` 迁出的默认布局：

| 角色 | 目录 | 工厂 key | 说明 |
|------|------|-----------|------|
| 结构光相机 | `cameras/vsensor/` | `rceshi_vsensor` | 已含 `VSensorSDK.py`（导入期不加载 DLL）；需自行放入厂商 `VSensorSDK.dll` |
| 节卡机械臂 | `robots/jaka/` | `rceshi_jaka` | 需将 `jkrc.pyd` 拷入该目录（参考原 `rceshi/package_app.bat`） |

应用侧适配器：`welding_app.backend.hardware.backends.rceshi_vsensor_camera`、`rceshi_jaka_robot`；通用路径准备：`prepend_bundle_search_path()`。

## 扩展其它厂商

- 在 `welding_app/backend/hardware/backends/` 下新增模块并实现 `RobotBackend` / `CameraBackend`。
- 在 `backends/__init__.py` 的 `register_builtin_backends()` 中注册。
- 在 `sdk/robots/<厂商>/` 或 `sdk/cameras/<厂商>/` 放置对应二进制，避免多厂商 DLL 混在同一目录。

占位（无硬件）后端：`stub_robot`、`stub_camera`。
