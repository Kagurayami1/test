# Todo：标题栏、工具栏与全局参数菜单

- ID：S02
- 状态：`[x]`
- 依赖：S01
- 旧项目：`qml/shell/TitleBar.qml`、`MainToolbar.qml`、`GlobalParamsMenu.qml`
- 当前实现：`REMAKE/shell/MainWindow.ui`、`REMAKE/shell/TitleBar.*`、`AIAssistButton.*`、`MainToolBar.*`、`GlobalParamsMenu.*`、`NavigationController.*`、`REMAKE/dialogs/AIAssistDialog.*`；AI 辅助展示页见 S02A。

交付：1:1 复刻按钮分组、文案、顺序、激活态、页面 key 和弹出层位置。

建议文件：`shell/TitleBar.*`、`shell/MainToolBar.*`、`shell/GlobalParamsMenu.*`、`shell/NavigationController.*`。

验收：

- [x] 导航统一经过 PageRegistry。
- [x] 工具栏按钮不创建页面业务数据。
- [x] 全局参数菜单不会被 3D 视口遮挡。
- [x] 图标占位符集中在资源目录且保持尺寸/对齐。
- [x] AI 辅助按钮按旧 QML 的宽度、旋转、颜色、文字和按压动效复刻；点击打开 S02A 定义的独立非模态展示页。
