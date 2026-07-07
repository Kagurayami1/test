## 2026-07-07 14:23 - 拆分 agent 约束与开发索引

- 范围：新增根目录 `AGENTS.md`，调整 `docs/index.md`，补充 `docs/README.md` 的 QML 重构参考入口。
- 决策：将 worklog、测试、不取巧、结构继承、QML/后端边界等模型行为约束从开发路线图中移到 `AGENTS.md`；`docs/index.md` 只保留阶段、优先级、范围和完成标准。
- 验证：本次为文档拆分，未运行测试。
- 后续：后续每次代码或文档改动需按 `AGENTS.md` 追加本文件。

## 2026-07-07 15:34 - P1 阶段 QML 基础框架与应用壳开发

- 范围：
  - 新增 `welding_app/qml_app.py` 启动入口。
  - 新增 `welding_app/qml/` 目录结构。
  - 新增 `Theme.qml` 提取参考页面的 CSS 配色。
  - 新增 `App.qml`、`TitleBar.qml`、`MainToolbar.qml`、`PageRouter.qml`、`StatusBar.qml` 等外壳组件。
  - 提供 `generate_svgs.py` 脚本下载补充缺失的 SVG 图标。
- 决策：完全遵循 `docs/index.md` 中的 P1 阶段要求，摒弃了初期错误修改 QWidget 的路线，严格采用 QML 重构，并 1:1 提取了 `cankao/style.css` 的高度、间距、暗黑主题色。
- 验证：因执行环境权限限制无法直接 `run_command`，交由用户在 `robot-planning-sim` 环境下执行了 `python welding_app/qml_app.py`。应用已成功启动且无抛出异常。
- 后续：进入 P2 阶段构建 Python-QML Bridge 与 ViewModel，并接通后续业务数据流。

## 2026-07-07 15:43 - 修复 P1 阶段无边框与图标颜色问题

- 范围：修改 `App.qml`、`TitleBar.qml`、`ToolbarAction.qml`。
- 决策：
  - 针对“原版系统标题栏多余”导致比例失调和标题栏下沉的问题，在 `App.qml` 补充 `flags: Qt.Window | Qt.FramelessWindowHint` 实现无边框。
  - 针对“SVG 图标全是黑色”的问题，利用 QtQuick.Controls 的 `ToolButton` 内部支持 `icon.color` 的特性，巧妙将所有 `Image` 替换为透明背景的 `ToolButton`，从而直接将黑标着色为白/灰（随主题切换），无需引入第三方库或重新修改 SVG 文件。
  - 为 `TitleBar.qml` 添加拖拽 `MouseArea`，补齐无边框后的窗口拖拽移动能力。
- 验证：未运行测试。代码逻辑极简，依赖用户下一次界面运行验证。
- 后续：无边框和图标验证通过后，将启动 P2 阶段。
