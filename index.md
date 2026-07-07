# CypWeld 融合版 PyQt (Qt Widgets) 开发说明文档

本文档记录了从 Web Demo 迁移至 PyQt (Qt Widgets) 桌面应用时的框架设计、样式约定及后续开发中需要重点注意的事项。

## 1. 设计风格与色彩约定 (QSS/Palette)
本 UI 采用了低饱和度的暗黑工业风为主基调，但在关键提示处使用了正常饱和度的色彩以示警醒。在 Qt 开发中，推荐使用 **QSS (Qt Style Sheets)** 或 **QPalette** 来全局管理这些颜色：

* **背景与框架 (低饱和)**：
  - 窗口背景、侧边栏 (`QDockWidget` / `QWidget`)、工具栏 (`QToolBar`) 及大部分面板均使用低饱和度的暗色（如 `#181818`, `#252526`），避免长期注视产生视觉疲劳。
  - 在 QSS 中可以定义统一的类名（属性）或对象名称选择器（`#objectName`）来应用这些颜色。
  
* **日志、信号与状态 (高饱和警示)**：
  - 为了引起操作员的注意，**日志信息**（警告、错误）和 **IO 信号灯**（如绿色运行指示、红色报警指示）采用正常/高饱和度的颜色。
  - **色彩参考**：
    - 正常/就绪/执行：`#4CAF50` (适用于 `QListWidget`/`QTextEdit` 的文本，或自定义绘制的信号灯)
    - 错误/警示/急停：`#F44336` 
    - 警告/挂起：`#FFC107` 

## 2. 页面布局与框架结构 (Qt Layouts & Widgets)
在 PyQt 中，推荐继承 `QMainWindow` 来构建这个桌面级工业应用：

- **Header (`无边框窗口自定义 Widget`)**：若需完全自定义标题栏，可隐藏默认系统边框 (`Qt.FramelessWindowHint`)，使用 `QWidget` + `QHBoxLayout` 绘制包含软件名称、用户、时间和最小化/最大化/关闭按钮的顶部区域。
- **Toolbar (`QToolBar` / `QWidget`)**：包含各大功能模块的图标按钮。可以使用 `QToolButton`，并设置为文本在图标下方显示 (`Qt.ToolButtonTextUnderIcon`)。
- **Main Content (`QSplitter` 或 `CentralWidget`)**：
  - **左侧边栏 (`QDockWidget` 或 左侧的 `QWidget`)**：
    - 使用 `QComboBox` 进行工件和图层选择。
    - 使用 `QTreeWidget` 或 `QTableWidget` 展示带有勾选框、进度条状态的焊缝任务列表。
  - **中央视图 (Central Widget)**：
    - **3D 渲染区**：可以使用 `QOpenGLWidget` 或集成专门的第三方 3D 引擎渲染层。
    - **悬浮面板**（系统状态、仿真控制）：可以在 3D 渲染控件的父级之上创建透明背景的子 `QWidget`，使用绝对定位（`setGeometry`）或重写 `resizeEvent` 来动态计算相对位置。
    - **底部分屏**：使用 `QTabWidget` 来切换显示“运行日志”(`QTextBrowser`/`QTextEdit`)、“报警信息”和“IO状态监控”。
  - **右侧边栏 (`QDockWidget` 或 右侧包含 `QScrollArea` 的 `QWidget`)**：
    - 将“执行控制”、“工艺参数”、“轴点动”等模块分别封装为自定义 `QWidget` 或 `QGroupBox`，通过 `QVBoxLayout` 进行垂直排版。

## 3. 后续开发注意事项
1. **图标资源管理 (.qrc)**：
   原来在 Web 中通过 CDN 使用的 FontAwesome 图标，在 PyQt 中建议将 SVG 或 PNG 格式的图标打包到 Qt 资源系统 (`.qrc` 文件) 中。另一种常见的做法是加载 FontAwesome 的 `.ttf` 字体文件，配合 `QFont` 和 Unicode 直接在 `QLabel` 或 `QPushButton` 上渲染图标。
   
2. **事件机制 (Signals and Slots)**：
   原本的 Web DOM 事件将完全替换为 Qt 的**信号与槽** (Signals and Slots)。例如右侧面板的按钮 `clicked` 信号需绑定到后端对应的逻辑槽函数。为保证主界面 UI 不卡顿，处理耗时的后台通信或仿真计算逻辑时，务必使用 `QThread` 或是 `QRunnable`。
   
3. **IO 信号灯控件的实现**：
   在 Qt 中，可以通过重写 `QWidget` 的 `paintEvent`，利用 `QPainter` 绘制圆形并填充不同颜色来模拟 LED 指示灯；也可以直接利用 `QLabel` 并动态切换 `setStyleSheet()` 中的 `border-radius` 与 `background-color` 来实现。推荐封装一个自定义的 `LedIndicator` 类以便全局复用。

4. **跨平台与高分屏适配 (High-DPI)**：
   工业软件常运行在不同分辨率与缩放比例的屏幕上。在使用 PyQt 开发时，注意在 `QApplication` 初始化前启用高分屏支持（如 `QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)`），以保证界面边缘和文字绘制的清晰度。
