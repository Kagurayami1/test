# newVisi Widget/C++ 重构索引

本文件只提供文档与 Todo 索引。实施步骤和验收标准请打开当前 Todo 对应的单个文件。

## 文档索引

| 文档 | 用途 |
| --- | --- |
| [`../AGENTS.md`](../AGENTS.md) | 全仓库开发、1:1 复刻、解耦、验证与上下文规则。 |
| [`worklog.md`](worklog.md) | 当前事实、决策和验证记录。 |
| [`目前的缺陷.md`](目前的缺陷.md) | 已有人工缺陷观察。 |

## 状态

| 标记 | 含义 |
| --- | --- |
| `[ ]` | 未开始 |
| `[~]` | 部分完成 |
| `[x]` | 已按对应 Todo 验收完成 |
| `[!]` | 被外部依赖或用户决策阻塞 |

## VTK 架构解耦索引

以下文档是 W04/W04B 完成后的独立架构整理，不改变原 Todo 的完成状态。默认一次只实施当前文档最早的一个未完成阶段。

| 文档 | ID | 范围 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| [`decoupleA.md`](decoupleA.md) | DEC-A | 公共 VTK 运行底座与现有工件预览迁移 | W04-W05、W04B、当前 W04C 基线 | `[x]` |
| [`decoupleB.md`](decoupleB.md) | DEC-B | 工件 Overlay、FPS、占位展示与 Viewport 解耦 | DEC-A | `[x]` |
| [`decoupleC.md`](decoupleC.md) | DEC-C | 工件 Scene/交互解耦与公共 PointCloudLayer | DEC-B | `[x]` |
| [`decoupleD.md`](decoupleD.md) | DEC-D | 多 VTK 消费者扩展前的初始化、测试与接口收口 | DEC-C | `[ ]` |

## Todo 索引

表格顺序即默认交付顺序。只打开当前行的 Todo 文件；依赖信息不足时再打开直接依赖文件。

| Todo 文件 | ID | 界面/范围 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| [`00-foundation.md`](todolists/00-foundation.md) | B00-B04 | 基线、工程骨架、页面注册、测试入口 | 无/组内递进 | `[x]` |
| [`00b-dependency-bootstrap.md`](todolists/00b-dependency-bootstrap.md) | B05 | 开发依赖清单、下载校验、展开、VTK 构建与环境激活 | B01、B04 | `[~]` |
| [`01-shared-capabilities.md`](todolists/01-shared-capabilities.md) | C01-C07 | 共享数据、仿真、几何、硬件、任务、参数服务 | B02、B04 | `[x]` |
| [`02-main-window.md`](todolists/02-main-window.md) | S01 | 主窗口与根页面栈 | B03-B04 | `[x]` |
| [`03-main-toolbar-menu.md`](todolists/03-main-toolbar-menu.md) | S02 | 标题栏、工具栏、全局参数菜单 | S01 | `[x]` |
| [`03b-ai-assist-page.md`](todolists/03b-ai-assist-page.md) | S02A | AI 辅助静态弹窗页 | S02 | `[x]` |
| [`04-status-bar.md`](todolists/04-status-bar.md) | S03 | 状态栏、时钟、全局状态 | S01、C06 | `[x]` |
| [`05-user-info-dialog.md`](todolists/05-user-info-dialog.md) | S04 | 用户信息对话框 | S01 | `[x]` |
| [`06-task-execution-page.md`](todolists/06-task-execution-page.md) | E01 | 任务执行页三栏骨架 | S01-S03 | `[x]` |
| [`07-task-sidebar.md`](todolists/07-task-sidebar.md) | E02 | 焊缝任务侧栏 | E01、C01、C06 | `[x]` |
| [`08-simulation-viewport.md`](todolists/08-simulation-viewport.md) | E03 | MuJoCo/OpenGL 仿真视口 | E01、C02 | `[x]` |
| [`08b-simulation-view-antialiasing.md`](todolists/08b-simulation-view-antialiasing.md) | E03B | 仿真视口抗锯齿 | E03 | `[x]` |
| [`09-simulation-overlays.md`](todolists/09-simulation-overlays.md) | E04 | 系统状态、播放、方向轴、TCP 浮层 | E03、C06 | `[x]` |
| [`09b-simulation-view-performance.md`](todolists/09b-simulation-view-performance.md) | E04B | 仿真视口性能（非功能） | E03、E03B、E04 | `[ ]` |
| [`10-bottom-monitor.md`](todolists/10-bottom-monitor.md) | E05 | 日志、报警、IO 底部监控 | E01、C06 | `[x]` |
| [`11-right-controls.md`](todolists/11-right-controls.md) | E06-E07 | 右侧控制栏与任务动作编排 | E02-E05、C04-C06 | `[x]` |
| [`12-workpiece-manager.md`](todolists/12-workpiece-manager.md) | W01-W02 | 工件目录、卡片和详情 | S01-S03、C01、C03 | `[x]` |
| [`13-workpiece-operations.md`](todolists/13-workpiece-operations.md) | W03 | 导入、重命名、删除和缩略图对话流程 | W01-W02、C03 | `[x]` |
| [`14-workpiece-preview.md`](todolists/14-workpiece-preview.md) | W04-W05 | 持久 VTK 大预览和焊缝工具条（不含管理详情侧栏） | W01-W03、C03 | `[x]` |
| [`14b-vtk-submenu.md`](todolists/14b-vtk-submenu.md) | W04B | VTK 视口交互、选面与观察辅助（不含管理详情侧栏） | W04-W05 | `[x]` |
| [`14c-workpiece-preview-sidebar.md`](todolists/14c-workpiece-preview-sidebar.md) | W04C | 工件预览二级菜单与可选管理详情侧栏 | W01-W03、W04-W05、W04B | `[~]` |
| [`15-device-management.md`](todolists/15-device-management.md) | D01-D02 | 设备管理页和安全动作 | S01-S03、C05-C06 | `[~]` |
| [`16-global-params-shell.md`](todolists/16-global-params-shell.md) | G00 | 全局参数菜单与分类容器 | S02、C07 | `[ ]` |
| [`17-welding-params.md`](todolists/17-welding-params.md) | G01 | 焊接参数页 | G00、C07 | `[ ]` |
| [`18-calibration-params.md`](todolists/18-calibration-params.md) | G02 | 标定参数页 | G00、C07 | `[ ]` |
| [`19-system-params.md`](todolists/19-system-params.md) | G03 | 系统参数页 | G00、C07 | `[ ]` |
| [`20-workpiece-params.md`](todolists/20-workpiece-params.md) | G04 | 工件参数页 | G00、C07 | `[ ]` |
| [`21-safety-params.md`](todolists/21-safety-params.md) | G05 | 安全参数页 | G00、C07 | `[ ]` |
| [`22-production-report.md`](todolists/22-production-report.md) | R01-R02 | 生产日报/月报 | S01-S03、C07 | `[~]` |
| [`23-registration-shell.md`](todolists/23-registration-shell.md) | X01 | 工件配准独立主窗口 | B02、B04 | `[ ]` |
| [`24-registration-workflow.md`](todolists/24-registration-workflow.md) | X02 | 配准流程与参数方案面板 | X01、C04-C05 | `[ ]` |
| [`25-registration-viewport.md`](todolists/25-registration-viewport.md) | X03 | 配准点云/网格视口 | X01、C03 | `[ ]` |
| [`26-registration-results.md`](todolists/26-registration-results.md) | X04 | 配准结果与导出面板 | X02-X03、C03-C04 | `[ ]` |
| [`27-path-planning-workbench.md`](todolists/27-path-planning-workbench.md) | X05 | 独立路径规划工作台 | B02、B04、C01-C03 | `[ ]` |
| [`28-path-planning-toolbar.md`](todolists/28-path-planning-toolbar.md) | X06 | 路径规划 VTK 浮动工具条 | X05 | `[ ]` |
| [`29-path-planning-dialogs.md`](todolists/29-path-planning-dialogs.md) | X07 | 路径规划特征/帮助对话框 | X05 | `[ ]` |
| [`30-legacy-launcher.md`](todolists/30-legacy-launcher.md) | X08 | 兼容启动器 | B00、用户决策 | `[ ]` |
| [`31-legacy-simulation.md`](todolists/31-legacy-simulation.md) | X09 | 旧独立 MuJoCo 仿真主窗 | X08、用户决策 | `[ ]` |
| [`32-obstacle-dialog.md`](todolists/32-obstacle-dialog.md) | X10 | 障碍物管理对话框 | X09、用户决策 | `[ ]` |
| [`33-weld-regeneration-cli.md`](todolists/33-weld-regeneration-cli.md) | X11 | 焊缝再生成 CLI | B04、C01、C03 | `[ ]` |
| [`34-acceptance-and-release.md`](todolists/34-acceptance-and-release.md) | A01-A04 | 集成验收、硬件、打包与收口 | 已纳入范围的全部 Todo | `[ ]` |
