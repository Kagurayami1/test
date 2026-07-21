# Todo：主窗口与根页面栈

- ID：S01
- 状态：`[x]`
- 依赖：B03、B04
- 旧项目：`qml_app.py` 的 `QmlHybridWindow`
- 当前实现：`REMAKE/shell/MainWindow.*`

交付：复刻无边框主窗口、窗口控制和普通页面/持久工件预览的根级关系。

建议文件：`shell/MainWindow.h/.cpp/.ui`、`shell/WindowChromeController.h/.cpp`。

验收：

- [x] 拖动、最小化、最大化/还原和关闭与旧主线一致。
- [x] 根页面栈支持普通页面区和持久工件预览页。
- [x] 主窗口不直接加载页面业务数据或调用硬件 SDK。
- [x] 最小尺寸、默认尺寸和关闭顺序有自动/人工验证。
