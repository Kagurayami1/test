# VSensor（与 `3d_reconstruction/rceshi/sdk` 同款）

本目录应包含：

- `VSensorSDK.py` — 已由仓库从 `3d_reconstruction/rceshi/sdk/VSensorSDK.py` 同步，并改为**延迟** `_Init()`（避免未放 DLL 时 `import` 崩溃）。
- `VSensorSDK.dll` — **请自行从厂商或原工程拷贝到本目录**（与 `.py` 同级），否则 `rceshi_vsensor` 后端在 `connect()` 时会报错。

后端类：`welding_app.backend.hardware.backends.rceshi_vsensor_camera.RceshiVsensorCameraBackend`（工厂 key：`rceshi_vsensor`）。
