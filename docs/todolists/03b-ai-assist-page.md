# Todo：AI 辅助静态弹窗页

- ID：S02A
- 状态：`[x]`
- 依赖：S02
- 来源：用户提供的 AI 辅助弹窗截图；灰黑色界面、空状态和底部输入框为本 Todo 的静态展示基线。
- 当前实现：`REMAKE/pages/ai_assist/AIAssistPage.*`、`REMAKE/dialogs/AIAssistDialog.*`、`REMAKE/resources/icons/ai_*.svg`。

交付：在现有 AI 辅助入口打开的非模态窗口中承载独立静态 page，复刻截图中的层级、比例、灰黑色调和主要控件槽位。

边界：本 Todo 只交付展示层。任务数据、输入编辑、历史记录、设置、新建任务、发送动作、信号槽和 AI 后端均不在本次范围内，静态文字与按钮需保持演示语义。

建议文件：`pages/ai_assist/AIAssistPage.h/.cpp/.ui`、`dialogs/AIAssistDialog.*`、`resources/icons/ai_*.svg`。

验收：

- [x] page 独立位于 `pages/ai_assist/`，Dialog 只负责窗口壳和 page 生命周期，不持有展示控件细节。
- [x] 页面包含顶部任务标题和图标操作区、关闭按钮、居中 AI 空状态和底部圆角输入框；不填充现有任务或具体模型信息。
- [x] 页面使用应用资源定位图标，不依赖绝对路径；灰黑背景、边框、文字层级和控件尺寸与截图结构一致。
- [x] 静态控件未伪造在线状态或真实后端能力，发送按钮等未接入动作。
- [x] 通过现有 shell 测试验证入口仍为非模态，并验证 page、任务标题、关闭按钮和输入提示存在；关闭按钮可关闭弹窗。
