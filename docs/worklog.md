# newVisi 工作记录

本文件只保留按时间和 Todo 划分的简要事实：做了什么、结果如何、还剩什么。具体命令、逐步排查、文件级操作和截图过程另行保留，不在此重复。

## 当前基线（2026-07-20）

- 旧项目主线以 `main_qml.py` 启动的混合界面为准，包含五个主页面、任务页 MuJoCo 视口、工件原生 VTK 预览和独立工具能力。
- `newVisi` 使用 `REMAKE/` 作为唯一 qmake 源树，采用 Qt 6.11.1、Qt Widgets、C++17；页面、模型、服务、渲染和硬件边界已经建立。
- 已完成：B00-B04、C01-C07、S01-S04、E01-E07、W01-W05；B05 依赖引导器已完成首个可用闭环但尚未做空目录全量联网验收，E04B 仿真性能、设备/参数/报表部分 Todo 仍未全部完成。
- 工件大预览已使用真实 VTK，支持 STL/PCD、焊缝、深度遮挡、持久页面生命周期，以及 W04B 的右键菜单、键盘相机、连续面选取、六向观察控件、虚拟轨迹球和真实渲染 FPS。
- W04C（工件预览二级菜单下可选的管理详情侧栏）已完成共享组件、页面级菜单和操作边界重构，当前因受限 PATH 与固定尺寸真实资源截图未补齐而保持部分完成；W04/W04B 的完成状态不包含该新增范围。
- 硬件仍使用安全 stub/离线边界，未接入真实机器人、焊机、相机和 IO 动作。
- 当前 `.git` 目录不可用，不能通过 Git 状态判断变更范围。

## 2026-07-14 - 建立重构文档与现状审查

- Todo：B00、B01 文档与现状核对。
- 做了什么：核对旧项目主线、独立工具、`newVisi` 工程和现有界面草稿；建立开发约束、索引、Todo 和工作记录文档。
- 结果：明确了主线范围、页面边界、数据来源、分层规则和安全边界；视觉基线及唯一 `.ui` 源仍需后续补齐。
- 验证：完成基础构建和短时启动检查；未完成旧项目逐页视觉对照、真实图形和硬件验证。

## 2026-07-14 - 按界面拆分 Todo 文档

- Todo：文档结构调整。
- 做了什么：将单体 Todo 拆为按页面、子界面和独立工具划分的 35 个 Todo 文件，并同步重写索引及开发约束。
- 结果：`index` 只保留索引，实施范围和验收条件归属各自 Todo；本次不改变实现状态。
- 验证：完成文档链接、Todo ID 和状态覆盖检查；未运行代码测试。

## 2026-07-14 - 完成 Task00 与 Task01

- Todo：B00-B04、C01-C07。
- 做了什么：整理唯一工程源树，建立应用上下文、页面注册、生命周期、共享数据/服务、MuJoCo、工件几何、日志、IO、参数和安全硬件抽象。
- 结果：基础架构和共享能力可独立构建与测试；硬件保持离线 stub，未伪造真实状态。
- 验证：Debug/Release 构建、基础/共享测试和页面启动截图通过；真实硬件及新项目 VTK/OpenGL 尚未验证。

## 2026-07-14 - 完成 Task02 与 Task03

- Todo：S01、S02。
- 做了什么：复刻无边框主窗口、标题栏、工具栏、导航、全局参数菜单和普通页/持久预览页根栈。
- 结果：页面按需创建，Popup 与原生视口层级边界确定；未接线动作保持未接入状态。
- 验证：壳层测试、Debug/Release 构建和 Windows 视觉截图通过；VTK 预览留给 W04。

## 2026-07-15 - 完成 Task04 与 Task05

- Todo：S03、S04。
- 做了什么：接入全局状态模型和状态栏；确认主线用户区只是文本，退役独立用户信息对话框。
- 结果：离线、演示、实时无数据、实时数据和断连状态有明确显示，不以固定值冒充实时数据。
- 验证：壳层/共享测试和 Windows 截图通过；未执行硬件命令。

## 2026-07-15 - 完成 Task06

- Todo：E01。
- 做了什么：完成任务执行页三栏骨架，固定左右栏、中央视口和底部监控宿主，清理越界业务读取。
- 结果：E02-E07 的业务控件和数据仍由各自 Todo 负责，页面只维护骨架生命周期。
- 验证：任务执行页专项测试、构建和截图通过；未运行 MuJoCo/OpenGL 与硬件集成。

## 2026-07-15 - 完成 Task07

- Todo：E02。
- 做了什么：完成焊缝任务侧栏、动态任务模型、选择/全选、工艺号编辑、进度和演示数据边界。
- 结果：静态布局保留在 `.ui`，任务行和状态由 `QAbstractTableModel` 提供；真实工件任务仍从 sidecar 读取。
- 验证：任务侧栏专项测试和 Debug/Release 构建通过。

## 2026-07-15 - 修复 Task07 任务表焦点与复选框

- Todo：E02 缺陷修复。
- 做了什么：修正首列焦点框错位，并完善复选框居中、单行选择和全选/全部取消切换。
- 结果：视觉焦点、选择摘要和进度状态保持一致。
- 验证：任务侧栏专项测试和 Debug/Release 构建通过。

## 2026-07-15 - 完成 Task08

- Todo：E03。
- 做了什么：接入持久 MuJoCo/OpenGL 仿真视口、模型清单、异步加载、复位、播放和相机同步。
- 结果：模型和资产从配置/资源边界加载，视图不生成运行数据；后续浮层和控制由 E04-E07 负责。
- 验证：仿真视口、任务页专项测试和真实 Windows 基础渲染验证通过。

## 2026-07-15 - 完成 Task09

- Todo：E04。
- 做了什么：完成系统状态、播放、速度、方向轴、TCP/电气遥测浮层，并补充成功渲染帧 FPS 诊断。
- 结果：浮层不遮挡视口命中，FPS 按真实渲染帧统计；页面停用或无帧时显示明确的 `--/0` 状态。
- 验证：浮层、仿真视口、任务页测试和 Windows 视觉检查通过。

## 2026-07-15 - 新增仿真视口性能 Todo

- Todo：E04B，状态保持未开始。
- 做了什么：记录当前帧率和 GPU 利用率观察，单独建立性能非功能需求。
- 结果：尚未确定跨硬件性能目标，不提前修改物理步数、定时器或渲染架构。
- 验证：文档-only；未运行性能测试。

## 2026-07-15 - 完成 Task08B 仿真视口抗锯齿

- Todo：E03B。
- 做了什么：为 MuJoCo 视口接入可配置 MSAA，默认使用 4×，并保留 QWidget 浮层清晰度。
- 结果：非法配置安全回退，运行中不重建持久视口；FXAA/SMAA 不进入当前范围。
- 验证：Debug/Release 构建、仿真视口/浮层测试和原生 Windows MSAA 对照通过。

## 2026-07-15 - 完成 Task10

- Todo：E05。
- 做了什么：完成日志、报警、IO 底部监控及对应 Qt Model，接入共享运行事件和离线状态语义。
- 结果：日志、报警和 16 路 DI/DO 不再使用固定在线值；页面激活/停用控制刷新生命周期。
- 验证：底部监控、任务页、仿真相关回归测试和 Windows 截图通过；未执行硬件采集。

## 2026-07-15 - 完成 Task11

- Todo：E06-E07。
- 做了什么：完成右侧七组控制栏、动态模型/参数、任务执行状态机、采集/点动/暂停/停止/取消和错误反馈。
- 结果：未接入动作统一禁用并显示“未接入”；所有点动和后台动作均有停止、取消和关闭路径。
- 验证：右侧控制、任务执行、构建和 Windows 视觉回归通过；未联调真实硬件。

## 2026-07-16 - 修复 Task10 小窗 IO 通道裁切

- Todo：E05 缺陷修复。
- 做了什么：让 DI/DO 概览根据可用宽度自适应单元格，修复小窗口下第 7、8 路被裁切。
- 结果：不改变通道数量、模型数据、面板层级或离线状态语义。
- 验证：底部监控、任务执行和右侧控制回归测试，以及原生 Windows 验证通过。

## 2026-07-16 - 完成 Task12

- Todo：W01-W02。
- 做了什么：完成工件目录扫描、分类树、搜索筛选、动态卡片、详情面板、共享选择和缩略图占位。
- 结果：目录加载可取消，列表和卡片共用选择模型；W03 操作按钮保留但未接入。
- 验证：工件管理测试、Debug 构建和 Windows 视觉检查通过。

## 2026-07-16 - 完成 Task13

- Todo：W03。
- 做了什么：完成 STL/PCD 导入、重命名、删除、sidecar 同步、只读/非法输入反馈和缩略图缓存。
- 结果：文件操作由服务和后台任务编排，过期缩略图结果不会覆盖当前选择；分类新建仍未接入。
- 验证：工件管理专项测试、构建、启动冒烟和 Windows 截图通过。

## 2026-07-16 - Task14 预览链路与缺陷修复阶段

- Todo：W04-W05。
- 做了什么：建立持久工件预览页、预览控制器、几何视口和焊缝工具条；修复详情文本、分类计数、标题栏、坐标对齐、PCD 性能、网格边线和窗口按钮问题。
- 结果：初期使用的临时绘制链存在遮挡能力不足，W04 在真实 VTK 接入前保持部分完成；W05 焊缝工具条完成。
- 验证：工件管理/预览测试和原生生命周期检查通过；真实 VTK 深度遮挡当时仍是遗留项。

## 2026-07-16 - 完成 Task14 真实 VTK 工件大预览

- Todo：W04-W05，状态改为完成。
- 做了什么：接入真实 VTK RenderWindow、STL/PCD/weld actor、深度缓冲、方向轴和持久生命周期，并保持 MuJoCo 与 VTK 的 OpenGL 格式隔离。
- 结果：工件预览具备真实深度遮挡、坐标对齐、点云显示、焊缝显示和稳定的打开/返回/关闭生命周期。
- 验证：Debug/Release 构建、offscreen/原生 Windows 预览测试、真实 STL/PCD 多角度截图和 50 次生命周期检查通过。

## 2026-07-16 - 修复 Task14 VTK 运行库部署

- Todo：W04-W05 完成态运行缺陷修复。
- 做了什么：补齐应用和测试产物的 VTK DLL 运行库部署，并支持增量构建恢复缺失 DLL。
- 结果：运行不再依赖手动把 VTK SDK 加入 `PATH`；安装包和最终发布清单仍属于 A01。
- 验证：Debug/Release 构建、DLL 闭包检查、offscreen 启动和原生 Windows 预览启动通过。

## 2026-07-16 - 修复 Task14 的 MuJoCo/VTK OpenGL profile 冲突

- Todo：W04-W05/E03 集成缺陷修复。
- 做了什么：分离应用默认 compatibility profile 与 VTK 预览所需 core profile，补充两类视口的 context 契约验证。
- 结果：MuJoCo 不再因 VTK 全局格式设置而启动失败，两个渲染后端可共存。
- 验证：带真实 MuJoCo/VTK 环境的 Debug/Release 启动、仿真视口和工件预览测试通过；未执行硬件动作。

## 2026-07-17 - 规范 W04B VTK 视口交互 Todo

- Todo：W04B。
- 做了什么：将四条口语化需求整理为右键菜单/虚拟轨迹球、键盘相机、STL 选面、左上角六向观察控件和 FPS 五类可验收范围。
- 结果：明确 W04B 不重复 W04 的 VTK 后端和生命周期；方向键步进、相机归零、点云选面边界和真实 OpenGL 验证要求已写入 Todo。
- 状态：W04B 保持未开始；本次为文档-only，未运行构建和测试。

## 2026-07-17 - 完成 W04B VTK 视口交互与观察辅助

- Todo：W04B。
- 做了什么：在 `GeometryViewport` 中实现空白区右键菜单、模型区右键缩放保留、`W/S/Q/E/A/D` 姿态控制、随 `ParallelScale` 换算的方向键平移、VTK cell picker、共享边 BFS 连续曲面高亮和选面状态清理；新增 `GeometryViewportOverlay`，提供六向预设观察点、随相机更新的坐标轴、可切换虚拟轨迹球和仅统计成功 VTK Render 的 FPS。页面只接入状态日志和激活/停用收口，未把动态状态写入 `.ui`。
- 事实/决策：连续曲面阈值集中为 35°，断开组件只能沿共享边传播；选面使用独立不可拾取 actor，不修改 STL/PCD 或焊缝 actor；应用默认 MuJoCo compatibility profile 与 `GeometryViewport` 的 VTK core profile 分工保持不变。截图入口改为合成包含 QWidget 浮层的视口图像，避免 raw framebuffer 覆盖观察控件。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 均重新 qmake 并构建通过，无项目 warning；Release offscreen `workpiece-preview` 为 14 passed / 4 skipped（原生 OpenGL 项按约定跳过）；Debug 和 Release 原生 Windows OpenGL 均为 18 passed / 0 failed / 0 skipped，覆盖空白菜单重复打开、模型右键缩放、拖动不误选、真实 VTK picker/高亮、PCD 边界、六向预设、FPS、深度遮挡、真实 STL 相机扫掠和 50 次打开/返回。
- 运行证据：受限 PATH 下 Debug offscreen 与 Release native 应用启动均退出 0；Release 应用入口使用真实 `减速机支座B(2).STL` 完成 1440x900 截图。日志和截图位于 `artifacts/task14b-vtk/native-debug.txt`、`native-release.txt`、`offscreen-release.txt`、`task14b-page-1440x900.png`、`app-release/`。
- 遗留问题：无；未执行任何硬件动作或厂家 SDK 调用。

## 2026-07-17 - 按视觉反馈修订 W04B 坐标系统与姿态轨迹球

- Todo：W04B 完成态视觉与输入缺陷修订。
- 做了什么：将左上角六按钮式观察面板改为随相机投影的 Blender 风格坐标系统，使用红、绿、蓝实心正向圆点和空心负向圆点，并为朝向镜头的轴保留不重叠的短投影；将原屏幕角落轨迹球改为依据场景中心和包围半径生成的 VTK 淡透明球面与三条彩色姿态环，使其包裹并跟随当前工件。
- 事实/决策：拦截 VTK interactor 默认的 `W/S` 线框/实体快捷键，`W/S` 只控制预览相机俯仰；线框显示保留为右键“显示选项”二级菜单中的显式开关，并与“工件姿态轨迹球”开关独立。轨迹球 actor 不可拾取，不遮断选面和原有鼠标交互；MuJoCo compatibility profile、VTK core profile 和 VTK DLL 部署边界保持不变。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新构建通过；Debug、Release 原生 Windows OpenGL `workpiece-preview` 均为 18 passed / 0 failed / 0 skipped，其中真实已显示 VTK 控件按 `W` 后相机俯仰改变且工件保持实体面；Release offscreen 为 14 passed / 4 skipped，跳过项均为约定的原生 OpenGL 验证。
- 运行证据：最终 `1440x900` 页面截图已人工复核，坐标圆点、淡透明包围球和三条姿态环可辨认，未出现图3式默认线框。日志与截图位于 `artifacts/task14b-vtk/native-debug.txt`、`native-release.txt`、`offscreen-release.txt` 和 `task14b-page-1440x900.png`。
- 遗留问题：无；未执行任何硬件动作或厂家 SDK 调用。

## 2026-07-17 - 修复 W04B 坐标投影、参考网格与菜单归属

- Todo：W04B 完成态视觉与交互回归修复。
- 做了什么：删除坐标浮层在朝向镜头轴上的虚构斜向投影，按真实相机深度决定中心端点和点击优先级；修正 `-Z` 观察的 view-up，使 `+X` 向右、`+Y` 向下。浮层缩为透明 `132×144`，负向圆点不再连接中心，悬停显示 `-X/-Y/-Z`，圆点改为半透明。VTK 场景新增 Z=0 水平参考网格；线框由全部三角边改为 42° 特征边；“选面功能”开关加入右键“显示选项”二级菜单，关闭时清除高亮并停止左键拾取。
- 事实/决策：水平网格使用 10 等分、22 条不可拾取线并关闭 bounds 参与，避免改变工件相机 framing；特征边只保留轮廓、明显折角、边界和非流形边。选面默认开启以保持原交互，开关只改变视口显示/拾取状态，不修改 STL、PCD、焊缝或后端数据。MuJoCo compatibility profile、VTK core profile 和 VTK DLL 部署边界未改动。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake 并构建通过，无项目 warning；Release offscreen `workpiece-preview` 为 15 passed / 4 skipped；Debug 和 Release 原生 Windows OpenGL 均为 19 passed / 0 failed / 0 skipped，覆盖 `-Z` 中心命中与屏幕方向、透明背景、半透明圆点、负轴悬停标签、网格 actor、特征边降密、二级菜单选面开关、真实 VTK picker、FPS、深度遮挡、真实 STL 相机扫掠和 50 次打开/返回。
- 运行证据：受限 PATH 下 Release 应用直接打开真实 `减速机支座B(2).STL` 并在 1800 ms 后退出 0；日志位于 `artifacts/task14b-vtk/feedback-fix-offscreen-debug.txt`、`feedback-fix-native-debug.txt`、`feedback-fix-offscreen-release.txt`、`feedback-fix-native-release.txt`，最终 `1440x900` 实体/特征边截图位于 `feedback-fix-native-release/`。
- 遗留问题：无；未执行机器人、焊机、相机、IO、生产目录硬件动作或厂家 SDK 调用。

## 2026-07-17 - 修复 W04B 线框曲面显示与线框选面

- Todo：W04B 完成态视觉与拾取缺陷修复。
- 做了什么：按反馈删除有限范围的 Z=0 参考网格；将仅显示 42° 特征边的方案替换为“约 400 面显示副本的连续拓扑边 + 12% 淡实体底色”。线框开启时不再隐藏原几何 actor，因此可直接拾取原始面；实体模式已有选面在切入线框后保留，在线框中清空、重新选面和退出线框也保持同一选面状态机。
- 事实/决策：线框显示副本使用 `vtkDecimatePro` 降采样并提取全部降采样拓扑边，保留组件和边界，同时不恢复原 STL 的全部三角边；拾取与连续面高亮仍基于原始几何，不以降采样副本改变 cell、STL/PCD、焊缝或后端数据。前一条记录中的有限参考网格与 42° 特征边方案已被本条修订取代。MuJoCo compatibility profile、VTK core profile 和 VTK DLL 部署边界未改动。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake/构建通过，无项目 warning；Debug/Release offscreen `workpiece-preview` 均为 16 passed / 4 skipped，曲面圆柱夹具从 3072 个原始三角面降为 616 条连续显示边；Debug/Release 原生 Windows OpenGL 均为 20 passed / 0 failed / 0 skipped，覆盖实体选面后切入线框仍保留、线框中点击空白清除、线框中直接重新选面、曲面线网、真实 STL、FPS、深度遮挡和 50 次打开/返回。
- 运行证据：受限 PATH 下 Release 应用直接打开真实 `减速机支座B(2).STL` 并在 1800 ms 后退出 0。日志位于 `artifacts/task14b-vtk/wireframe-fix-offscreen-debug.txt`、`wireframe-fix-native-debug.txt`、`wireframe-fix-offscreen-release.txt`、`wireframe-fix-native-release.txt`；最终曲面夹具和真实 STL 线框截图位于 `wireframe-fix-native-release/`。
- 遗留问题：无；未执行机器人、焊机、相机、IO、生产目录硬件动作或厂家 SDK 调用。

## 2026-07-17 - 修复 W04B 滚转方向、连续旋转与视角重置

- Todo：W04B 完成态键盘与标题栏视觉缺陷修复。
- 做了什么：交换 `A/D` 对 VTK camera roll 的符号，使 `A` 为向左滚转、`D` 为向右滚转；删除 W/S 键盘俯仰和鼠标旋转的 ±89° 钳制，三组旋转键可连续跨越 180° 和多圈且混用鼠标时不跳变；新增空格键调用默认工件视角重置。主窗口及工件大预览标题栏的当前用户、时间均改为白色。
- 事实/决策：空格重置恢复默认方位角 `-45°`、俯仰角 `35°`、滚转角 `0°`、缩放 `1.0` 和零平移；不改变实体/线框、选面、焊缝或模型数据。白色元数据由规范 `.ui` 源文件样式表持有，没有修改生成的 `ui_*.h`。MuJoCo compatibility profile、VTK core profile 和 VTK DLL 部署边界未改动。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake 并构建通过，无项目 warning；两种配置下 offscreen `workpiece-preview` 均为 16 passed / 4 skipped、`shell` 均为 9 passed / 0 failed；Debug/Release 原生 Windows OpenGL `workpiece-preview` 均为 20 passed / 0 failed / 0 skipped，覆盖 `A/D` 正反方向、三组键盘旋转累计超过 180°、空格恢复默认状态、真实 VTK 渲染和标题栏白色调色板。
- 运行证据：受限 PATH 下 Release 应用直接打开真实 `减速机支座B(2).STL` 并在 1800 ms 后退出 0；日志位于 `artifacts/task14b-vtk/keyboard-fix-*.txt`，最终白色用户/时间的 `1440x900` 截图位于 `artifacts/task14b-vtk/keyboard-fix-native-release/task14b-page-1440x900.png`。
- 遗留问题：无；未执行机器人、焊机、相机、IO、生产目录硬件动作或厂家 SDK 调用。

## 2026-07-17 - 修复 W04B 选面后 W 触发橙色线框

- Todo：W04B 完成态键盘与选面显示状态回归修复。
- 做了什么：在创建橙色选面 actor 时显式设为实体面，并在键盘相机操作后的显示状态恢复中同时恢复工件 actor 与选面 actor；新增真实 VTK 回归，先选中连续面再按 `W`，断言相机正常俯仰、选面数量不变、工件线框开关仍关闭且橙色高亮保持实体面。
- 事实/决策：根因是 VTK interactor 的默认 `W` 快捷键会修改场景 actor 的 representation；原有隔离逻辑只恢复了工件 actor，没有恢复独立的橙色选面 actor。修复不禁用 W 相机控制，也不改变显式“线框模式”的菜单状态、连续面算法、STL/PCD、焊缝或后端数据。MuJoCo compatibility profile、VTK core profile 和 VTK DLL 部署边界未改动。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 构建通过；两种配置下 offscreen `workpiece-preview` 均为 16 passed / 4 skipped；Debug/Release 原生 Windows OpenGL `workpiece-preview` 均为 20 passed / 0 failed / 0 skipped，真实覆盖“选面 -> W”路径；Release 应用受限 PATH 下加载真实 `减速机支座B(2).STL`，1800 ms 后退出 0。
- 运行证据：日志位于 `artifacts/task14b-vtk/selection-w-fix-offscreen-debug.txt`、`selection-w-fix-native-debug.txt`、`selection-w-fix-offscreen-release.txt`、`selection-w-fix-native-release.txt`。
- 遗留问题：无；未执行机器人、焊机、相机、IO、生产目录硬件动作或厂家 SDK 调用。

## 2026-07-17 - 编写 GeometryViewport / Overlay 解耦指导

- Todo：W04/W04B 完成态后续架构整理，文档-only，不改变现有完成状态。
- 做了什么：新增 `docs/decoupleA.md`，记录 `GeometryViewport`、VTK 场景、相机交互、Overlay、FPS、右键菜单和页面生命周期的目标边界，并给出 A0-A6 分阶段迁移顺序、文件建议、测试迁移和逐阶段验收门槛。
- 事实/决策：Overlay 可为保持 QWidget 叠层继续以 Viewport/host 作为 Qt parent，但必须由 Page/Presenter 创建，Viewport 不再依赖具体 Overlay；只共享小型生命周期/状态契约，不合并 MuJoCo compatibility profile 与 VTK core profile，也不借解耦改变视觉、选面、线框、焊缝或持久 RenderWindow 行为。
- 验证：已核对 `docs/index.md`、W04/W04B Todo、相关 worklog 以及当前 `GeometryViewport`/`GeometryViewportOverlay` 职责；本次未改代码，未运行构建和测试。

## 2026-07-17 - 拆分 GeometryViewport 解耦指导

- Todo：W04/W04B 完成态后续架构整理，文档-only，不改变现有完成状态。
- 做了什么：将原 `docs/decoupleA.md` 的 A0-A6 拆成两份可独立交付的指导。`decoupleA.md` 只保留 A0-A3，覆盖行为基线、中立状态/FPS、Overlay 反向依赖以及菜单/展示层；新增 `docs/decoupleB.md`，以 B1-B4 承接纯几何算法、VTK Scene、相机/输入与 API/生命周期所有权。
- 事实/决策：A3 必须形成可构建、可运行、可验证和可回退的停靠点；B 明确依赖 A0-A3 全部验收，不允许在 Overlay/菜单反向依赖未清除时同时大规模拆 VTK 场景。两份文档都保留 MuJoCo compatibility profile 与 VTK core profile 分离、持久 RenderWindow 和单一渲染调度器契约。
- 验证：已检查 A 仅包含 A0-A3、B 仅包含 B1-B4、双向文档链接、UTF-8 内容、Markdown 代码块与行尾空白；本次未改代码，未运行构建和测试。
- 遗留问题：A0-A3 与 B1-B4 均尚未实施；实施时仍须逐阶段记录 Debug/Release、offscreen、原生 Windows OpenGL、受限 PATH 启动、截图和 50 次生命周期验证。

## 2026-07-17 - S02 AI 辅助入口动效与非模态占位弹窗

- Todo：S02 增量验收。
- 做了什么：按旧项目当前 `AIAssistButton.qml` 复刻标题栏 AI 辅助按钮的四片图标、`32 -> 85` 展开、OutBack 宽度/旋转、悬停色、文字淡入和按压缩放；点击后打开独立 `AIAssistDialog`。该阶段的 `testtest` 占位内容已由后续 S02A 静态展示页取代。
- 事实/决策：弹窗明确使用 `Qt::NonModal`，由主窗口持有但不阻塞主界面；按钮绘制和动画封装在 `AIAssistButton`，标题栏只转发请求，不引入页面业务数据。`.ui` 保存固定入口和真实“AI辅助”文案，不保存运行态动画值。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake 并构建通过；Debug/Release offscreen `NEWVISI_TEST_SUITE=shell` 均为 10 passed / 0 failed；Debug 原生 Windows `shell` 为 10 passed / 0 failed，覆盖收起/展开几何、颜色、旋转、文字、按压缩放、右侧对齐、非模态属性和占位内容；原生截图位于 `artifacts/ai-assist/native-debug/`。
- 遗留问题：AI 功能内容和后端尚未接入；本阶段未发送任何硬件命令。静态展示页由 S02A 单独验收。

## 2026-07-17 - 建立 W04C 工件预览管理详情侧栏 Todo

- Todo：W04C。
- 做了什么：核对当前 W04/W04B 完成状态和 `WorkpieceManagerPage` 右侧 `workpieceDetailPanel` 的实际字段、按钮、对话框及操作链路；新建独立 Todo，明确将该侧栏作为预览页“显示选项”二级菜单下的可选页面级组件。
- 事实/决策：本次只迁移截图中的右侧详情栏，不迁移管理页左侧分类/文件列表和目录工具栏；默认隐藏以保持既有 W04/W04B 视口基线。详情视图、catalog/details 状态、重命名/删除服务和确认对话框应共享，禁止嵌入 `WorkpieceManagerPage` 或让 `GeometryViewport` 依赖管理业务。
- 状态：W04C 保持未开始；本次为文档-only，未修改代码，未运行构建、测试或截图验证。
- 遗留问题：A0-A6 尚未实施；后续必须一次只交付一个阶段，并执行 Debug/Release、offscreen、原生 Windows OpenGL、受限 PATH 启动、截图和 50 次生命周期验证。

## 2026-07-17 - S02A AI 辅助静态弹窗页

- Todo：S02A。
- 做了什么：新增 `pages/ai_assist/AIAssistPage.*`，将截图中的任务标题区、图标操作区、AI 空状态和底部输入框拆成独立 page；移除“现有任务”静态列表和具体模型文案，补充可用的关闭按钮；`AIAssistDialog` 只保留非模态窗口壳，并通过 Qt Resource System 引入 AI 辅助图标。
- 事实/决策：本次只实现展示层，页面不填充任务数据或具体模型，历史、设置、发送和批准动作保持静态演示；关闭按钮通过 page 信号通知 Dialog 关闭，不创建页面业务数据，也未接入 AI 或硬件后端。输入框边框使用 page 内部明确的圆角 QFrame，左右保留安全边距，避免边框贴边裁切。
- 验证：已补充 `TestShell` 对 page 结构、任务标题、关闭按钮、无现有任务列表和输入提示的断言；本次修改的 `uic`、`AIAssistDialog`/`AIAssistPage` 与 `TestShell` 定向编译均通过。此前版本已完成 offscreen/原生 AI 专项 shell 验证；本次关闭按钮与新版布局尚未重新运行完整测试，因为完整 shell 重建会触发旧 `WorkpieceManagerPage` 的缺失 include、类型冲突和 UI/CPP 字段不一致问题；未把该无关问题带入 S02A。
- 遗留问题：AI 辅助真实数据模型、输入编辑和后端信号槽留待后续 Todo；本次未发送任何硬件命令。

## 2026-07-17 - 实施 W04C 工件预览管理详情侧栏

- Todo：W04C，范围为工件管理页右侧详情栏在持久预览页中的页面级复用，以及现有右键“显示选项”菜单的组合归属。
- 做了什么：新增 `WorkpieceDetailsState`、共享 `WorkpieceDetailsSidebar` 和可复用重命名/删除对话框；将目录详情单项查询补到 `WorkpieceDataService`；新增页面无关的 `WorkpieceOperationsService`，管理页旧 `WorkpieceCommandController` 仅保留兼容别名；预览页新增 `WorkpiecePreviewSidebarPresenter` 组合菜单、侧栏和操作状态。`GeometryViewport` 只发出语义化右键菜单请求，不再创建菜单或持有详情业务；MainWindow 为管理页和预览页注入同一组工件操作/缩略图服务。
- 事实/决策：侧栏仍使用 `workpieceDetailPanel` 的 320px 布局和字段 objectName；预览页默认隐藏，详情 action 为页面级 checkable 状态；预览页不嵌入管理页、不访问管理页私有 UI/模型；删除当前工件先取消加载并清空 VTK 场景、详情状态，再请求返回管理页；未改变 RenderWindow、surface、context 和持久预览页所有权边界。
- 验证：使用 Qt 6.11.1 + MinGW 13.1，显式 PATH 执行 Debug/Release qmake 与构建；执行 `NEWVISI_TEST_SUITE=workpiece-manager` 与 `NEWVISI_TEST_SUITE=workpiece-preview` 的 `QT_QPA_PLATFORM=offscreen` 测试，Debug/Release 均退出码 0；非 offscreen 的 Release `workpiece-manager` 与 `workpiece-preview` 测试也均退出码 0，预览专项 18 个测试函数中 2 项因未设置 `NEWVISI_LEGACY_ROOT` 跳过；预览回归覆盖现有 50 次持久页面循环。新增/迁移的菜单测试覆盖详情 action 默认关闭及显隐同步。测试工程 Debug/Release qmake/构建通过。
- 遗留问题：W04C 仍为部分完成；尚未完成受限 PATH 启动和固定 1440x900 截图/真实旧项目资源捕获，因此 Todo 状态保持 `[~]`。本次未发送机器人、焊机、相机、IO 或其他硬件命令。

## 2026-07-17 - 修正 W04C 管理页详情栏触发与文字颜色

- Todo：W04C 管理页行为回归。
- 做了什么：在工件列表工具栏新增“详情”按钮，并将卡片点击、左侧文件列表点击和 Controller 选择变化改为只同步当前工件；只有“详情”按钮展开右侧栏，双击卡片只请求大窗口预览。关闭侧栏后切换工件不再自动重开；侧栏已打开时仍跟随选择更新；选择清空时自动关闭并禁用“详情”。共享 `WorkpieceDetailsSidebar` 内的标签、值和路径文本统一为白色。
- 事实/决策：展开意图仍由 `WorkpieceManagerPage` 持有，字段颜色由共享侧栏组件持有；没有把管理页选择逻辑下沉到共享组件，也没有增加预览页到管理页的依赖。移除了焊缝值标签的页面内绿色例外，保证侧栏信息文字颜色一致。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug core 与测试工程构建通过；`NEWVISI_TEST_SUITE=workpiece-manager` 在 offscreen 和原生 Windows 下均为 9 passed / 0 failed，覆盖显式展开、关闭后切换保持关闭、打开时跟随选择、双击不展开和白色 palette；`NEWVISI_TEST_SUITE=workpiece-preview` offscreen 为 16 passed / 0 failed / 4 skipped，跳过项均要求真实 Windows OpenGL 表面。
- 遗留问题：W04C 的受限 PATH 启动与固定 1440x900 真实旧项目资源截图仍待补齐，状态保持 `[~]`；本次未发送任何硬件命令。

## 2026-07-20 - 重划 DEC-A/DEC-B 并新增 DEC-C

- Todo：DEC-A、DEC-B、DEC-C，文档-only；不改变 W04/W04B/W04C 的现有状态。
- 做了什么：按 252k 上下文限制把 VTK 解耦重划为三个可独立运行和回退的交付点：DEC-A 抽取 `VtkViewportBase`/`VtkRenderScheduler` 并先迁移现有工件预览；DEC-B 将工件 Overlay、FPS 和占位展示移到页面 Presenter；DEC-C 拆工件 Scene/交互，并只提取职责单一的 `VtkPointCloudLayer`。同步在 index 建立依赖顺序，并修正 W04C 对旧菜单所有权的过时描述。
- 事实/决策：现有工件预览必须是公共底座的第一个真实消费者，类名和 `.ui` 在功能迁移期保持稳定；未来 Simulation 图像页和重建页只共享类代码，各自独占 RenderWindow、renderer、actor 和 layer 实例。`vtk.pri` 继续只处理链接/部署；最终解绑遵循 VTK 9.3 `setRenderWindow(nullptr)` 已负责 Finalize 的契约，禁止手工 Finalize 后再次解绑。
- 验证：已检查三份文档的单向依赖、阶段边界、官方 Qt/VTK 生命周期链接、index 路由、W04C 相对链接、UTF-8 内容和 Markdown 结构；本次未改生产代码，未运行构建、测试或截图。
- 遗留问题：DEC-A/B/C 均保持 `[ ]`。实施时默认一次只做最早未完成的一个子阶段，并逐阶段记录 Debug/Release、offscreen、原生 Windows OpenGL、受限 PATH、固定截图和 50 次生命周期结果。

## 2026-07-20 - 建立 B05 可重复依赖引导器

- Todo：B05。
- 做了什么：新增 `dependence/` 声明式清单、XSD、PowerShell 引导/激活脚本和离线自测，锁定 Qt 6.11.1、MinGW 13.1.0、CMake 3.30.5、Ninja 1.12.1、VTK 9.3.1 与可选 MuJoCo 3.10.0；qmake 增加仓库托管 VTK SDK 候选。
- 结果：依赖可按拓扑只补缺，下载带缓存/哈希/安全展开/并发锁，VTK 按当前 ABI 源码构建；MuJoCo 和 VC++ Runtime 保持可选且不伪造接入。发布运行库闭包仍归 A04。
- 验证：清单/XSD 验证与只读状态检查通过；离线微型归档回归 5 passed，覆盖损坏哈希拒绝、展开、幂等和 DTD/XXE 拒绝；使用现有已验证 SDK 的 Debug/Release qmake 配置通过。未运行真实依赖下载、VTK 全量重编、项目编译或图形/硬件测试。
- 遗留问题：需在空托管目录完成全量联网安装、VTK 构建、Debug/Release qmake 与托管 MuJoCo 真实启动后，B05 才可改为 `[x]`。

## 2026-07-21 - 完成公共 VTK 运行底座与工件预览迁移

- Todo：DEC-A（A0-A3）。
- 做了什么：新增 `rendering/vtk/VtkRenderScheduler` 与 `VtkViewportBase`，将 RenderWindow、renderer、渲染合并、surface/context、帧计数和单次解绑统一下沉；`GeometryViewport` 保留工件场景、输入、Overlay 与占位展示，并删除旧 `GeometryRenderScheduler`。Controller 不再关闭借用 Viewport，Page 明确按 Controller、Presenter、Viewport 收口，取消/关闭后拒绝迟到加载与 Presenter 回调。
- 结果：公共底座不含工件数据或 actor 语义，生产代码不再存在手工 `Finalize()`；工件页类名、`.ui`、RenderWindow/context identity、视觉和 W04/W04B/W04C 当前交互保持不变。DEC-B/DEC-C 未提前实施。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake 与构建通过；工件预览 offscreen 均为 20 passed / 0 failed / 4 skipped，真实 Windows OpenGL + 旧项目资源均为 24 / 0 / 0；shell 均为 10 / 0 / 0，MuJoCo 原生 simulation-viewport 均为 11 / 0 / 0。受限 PATH 下 Release 工件专项为 20 / 0 / 4，应用保持运行 3 秒且 62 个部署 VTK DLL 可用；`artifacts/decoupleA/` 已保存并目检 `1440x900` 与相机/线框截图。
- 遗留问题：无 DEC-A 遗留；Overlay/FPS/占位展示与 Scene/交互拆分仍分别归 DEC-B/DEC-C。未执行机器人、焊机、相机、IO 或厂家 SDK 动作。

## 2026-07-21 - 完成工件预览展示层解耦

- Todo：DEC-B（B0-B3）。
- 做了什么：新增页面私有 `FrameRateSampler`、`WorkpieceViewportOverlay` 和 `WorkpieceViewportPresenter`，由 `WorkpiecePreviewPage` 组合 Overlay、FPS 与占位层；中立方向/相机快照移入 `VtkViewState`。`GeometryViewport` 不再包含、创建或代理具体展示对象，既有 SidebarPresenter 继续独占右键菜单与 QAction。
- 结果：Overlay 可脱离 VTK/Viewport 独立测试，FPS 只累计底座发布的成功帧；停用/恢复不重建对象或连接，50 次切换中 Viewport、Presenter、Overlay、sampler、RenderWindow 和 context 身份稳定，最终关闭按 Controller、SidebarPresenter、ViewportPresenter、Viewport 幂等收口。Scene、相机输入、picker、线框和选面仍留给 DEC-C。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake 与构建通过；另在 Qt Creator 实际 Debug shadow build `REMAKE/build/Desktop_Qt_6_11_1_MinGW_64_bit_Debug` 递归刷新三个子工程 Makefile 后完整构建通过，确认已删除的 `GeometryViewportOverlay.h` 仅会残留在旧 qmake 依赖中。工件预览 offscreen 均为 20 passed / 0 failed / 4 skipped，原生 Windows OpenGL + 旧项目资源均为 24 / 0 / 0；shell 均为 10 / 0 / 0，原生 MuJoCo `simulation-viewport` 均为 11 / 0 / 0。受限 PATH 下 Release 工件专项为 20 / 0 / 4，应用保持运行 3 秒且 62 个部署 VTK DLL 可用；`artifacts/decoupleB/` 已保存测试报告和固定截图并完成目检。
- 遗留问题：无 DEC-B 遗留；DEC-C 保持 `[ ]`，本次未迁移 Scene/actor/交互算法，未执行机器人、焊机、相机、IO 或厂家 SDK 动作。

## 2026-07-21 - 完成工件 VTK Scene、交互与点云层解耦

- Todo：DEC-C（C0-C4）。
- 范围与结果：新增纯 `ContinuousSurfaceSelector`、公共 `VtkPointCloudLayer`、工件私有 `WorkpieceGeometryScene` 与 `WorkpieceInteractionController`；`GeometryViewport` 机械移动到 `pages/workpiece_preview/rendering/`，只负责 Qt 输入适配、语义信号和 `requestRender()`，不再保存具体 actor/polydata、picker、连续面算法或相机交互状态机。
- 事实/决策：PointCloudLayer 不含文件 IO、页面、Overlay 或 Render；Scene/Layer 借用 renderer 并在 Base 解绑 RenderWindow 前清场；每个 Viewport 独占 VTK 对象。未来 Simulation 图像页和重建页未预写 API，也不依赖工件 Scene/Interaction。
- 验证：Qt 6.11.1 + MinGW 13.1 Debug/Release 重新 qmake 与完整构建通过；纯连续面专项均 4 / 0 / 0；工件专项 offscreen 均 22 / 0 / 4、原生 Windows OpenGL + 真实旧项目资源均 26 / 0 / 0；shell offscreen/native 均 10 / 0 / 0；使用现有 MuJoCo 运行库的原生 simulation-viewport 均 11 / 0 / 0。Release 受限 PATH 启动保持运行 3 秒；`artifacts/decoupleC/` 保存报告、1440x900、线框和四向真实 STL 截图并已目检。
- 遗留问题：无 DEC-C 遗留；未执行机器人、焊机、相机、IO 或厂家 SDK 动作。

## 2026-07-21 - 规划 DEC-D 多 VTK 消费者扩展前收口

- Todo：DEC-D，文档-only；不改变 DEC-A/B/C、W04/W04B/W04C 的完成状态。
- 做了什么：新增 `docs/decoupleD.md`，将公共 VTK 模块初始化归位、工件预览测试按所有者拆分、Viewport 跨层诊断代理收窄依次规划为 D1-D3；同步在 index 建立 DEC-C -> DEC-D 依赖。
- 事实/决策：现有 `SimulationViewport` 是 MuJoCo“镜像”视口；未来任务“图像”Tab 与未来独立点云重建页均尚未实现、类名未定。已修正 DEC-A/C 中像现有类型一样出现的推测类名。D3 必须在 D2 后实施，避免为旧测试保留错误的 Viewport 诊断边界。
- 验证：已核对当前 `VtkViewportBase.cpp`、`GeometryViewport.h/.cpp`、`TestMain.cpp`、`tests.pro` 和 `TestWorkpiecePreview.cpp` 的实际结构，并检查 DEC-D 的阶段依赖、范围、验收项与索引状态；本次未改生产代码，未运行构建、测试、原生图形或截图验证。
- 遗留问题：DEC-D 保持 `[ ]`；后续默认一次只实施最早未完成阶段，并在 D1-D3 全部通过前不创建任务“图像”Tab 或重建页的 VTK 实现。
