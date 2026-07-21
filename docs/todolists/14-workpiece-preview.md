# Todo：工件原生大预览

- ID：W04-W05
- 状态：`[x]`
- 依赖：W01-W03、C03
- 旧项目：`WorkpieceGeometryPreviewPage`、`WorkpiecePreviewController`
- 当前实现：`pages/workpiece_preview/` 根级页面与控制器、`rendering/GeometryViewport.*`、`rendering/vtk.pri`；管理页右侧详情侧栏的预览内复用属于后续 W04C，不计入本 Todo

## W04 持久 VTK 页面 `[x]`

交付：独占 `GeometryViewport` 的根级持久 QWidget 页面，使用真实 VTK `vtkGenericOpenGLRenderWindow` 和 `QVTKOpenGLNativeWidget` 渲染 STL/PCD/weld actor，支持旋转、平移、缩放、返回和 Esc。

实现文件：`pages/workpiece_preview/WorkpiecePreviewPage.*`、`pages/workpiece_preview/WorkpiecePreviewController.*`、`rendering/GeometryViewport.*`、`rendering/GeometryRenderScheduler.*`、`rendering/vtk.pri`。

完成事实：

- 根级持久链路保持 `QMainWindow -> QStackedWidget -> WorkpiecePreviewPage -> GeometryViewport`；管理页只发出路径，根窗口负责 `present + show`，返回和 Esc 只停用渲染并切回壳页。
- 应用默认 OpenGL 格式为 3.2 compatibility profile，满足任务页 MuJoCo 的 compatibility API 与 `ARB_framebuffer_object` 要求；`GeometryViewport` 单独请求 VTK 的 3.2 core profile，两类持久视口不再争用同一种不兼容格式。
- `GeometryViewport` 已从旧 Qt/QPainter/OpenGL 绘制链切换为 `QVTKOpenGLNativeWidget`，内部持有一个 `vtkGenericOpenGLRenderWindow`、一个 renderer、实体/点云 actor、焊缝 actor 和方向轴 marker。
- STL 使用 `vtkPolyData -> vtkCleanPolyData -> vtkPolyDataNormals -> vtkPolyDataMapper`，实体面不绘制三角网格边线；PCD 使用 VTK vertices actor，保留真实 183,714 点点云路径。
- 焊缝通过 VTK line actor/tube 渲染，并与实体共享同一 render window/depth buffer；不会再出现特定视角下的 CPU painter 排序穿透。
- STL 按旧主线坐标规则优先对齐同主名 `.sampled.pcd`/`.pcd`，无 PCD 时回退到 weld sidecar；真实 `减速机支座B(2)` 已恢复约 `(-108.575, -115.898, -16.034) mm` 的 CAD 原点平移。
- 关闭应用时先幂等 shutdown，再停止共享后台任务；50 次打开/返回期间 Page、Viewport、RenderWindow、父对象和渲染表面身份不变。

问题诊断：

- 用户截图中的“乱三角/穿透”不是 STL 网格坏面、法线错乱或 z-fighting。实测 `减速机支座B(2).STL` 为闭合网格，无退化三角、重复三角、边界边或非流形边。
- 旧实现用 `QPainter` 按三角平均 Z 做 CPU 排序，没有 per-pixel depth test；相机和工件夹角接近时，平均深度排序会把本应被挡住的局部面画到前面。
- 新实现由 VTK/OpenGL 深度缓冲裁决每个像素的遮挡。专项测试把黄色内部焊缝放入闭合 cube 内，真实 Windows OpenGL 下可见物体像素大于 1000，泄漏黄色像素小于 5。

## W05 焊缝工具条 `[x]`

交付：同名 `*.welds.json` 的焊缝选择、高亮设定、下一条、显示全部和隐藏。

完成事实：sidecar 由 `WorkpieceDataService` 读取，Controller 管理焊缝状态并调用视口高层 API；UI 只呈现列表和命令结果。无 sidecar、空数组、非法 JSON、后发切换淘汰旧结果、选中高亮、循环下一条、显示全部和隐藏均有自动化覆盖。

## 验证记录

- Qt 6.11.1 qmake + MinGW 13.1：Debug/Release 均重新配置并构建通过，Task14 VTK 集成编译日志无项目 warning。
- VTK SDK：本机使用 repo-local `build-vtk-install`，由 VTK 9.3.1 + Qt 6.11.1 + MinGW 13.1 构建；`rendering/vtk.pri` 支持 `NEWVISI_VTK_ROOT_RELEASE`/`NEWVISI_VTK_ROOT_DEBUG` 覆盖。
- VTK 运行库：应用和测试目标把所选 SDK `bin` 下的全部 DLL 声明为构建输出，普通 Debug/Release 构建会自动复制到产物 `bin`；增量构建会恢复被删除的单个 DLL，运行不再依赖把 VTK SDK 加入 `PATH`。
- Debug/Release offscreen：`workpiece-preview` 均为 8 passed、0 failed、2 skipped；`workpiece-manager` 均为 9 passed、0 failed、0 skipped；`shell` 均为 9 passed、0 failed、0 skipped。
- Debug/Release 原生 Windows：`workpiece-preview` 均为 10 passed、0 failed、0 skipped；`shell` 均为 9 passed、0 failed、0 skipped。
- 原生 `workpiece-preview` 覆盖真实 STL 多角度相机扫掠、VTK 深度缓冲内部焊缝遮挡、真实 183,714 点 ASCII PCD 解析、sidecar 边界和 50 次持久预览生命周期。
- Release 应用入口使用旧项目真实 STL/PCD 生成截图：`artifacts/task14-vtk/app-stl-current/`、`artifacts/task14-vtk/app-pcd-current/`；相机扫掠截图位于 `artifacts/task14-vtk/camera-sweep/`。
- OpenGL 共存回归：Qt Creator Debug 真实 Windows 下 `simulation-viewport` 为 11 passed、`workpiece-preview` 为 10 passed；Release offscreen 分别为 10 passed/1 skipped 和 8 passed/2 skipped。带真实 MuJoCo 3.10.0 环境的 Debug/Release 默认任务页、Debug 真实 STL 预览启动均退出码 0。

未运行：未执行机器人、焊机、相机、IO 或生产目录硬件/外部动作。Qt 运行库部署、安装包和最终发布清单仍属于 A01；W04-W05 的 VTK 运行库已随构建产物自动部署。

## 与 W04C 的边界

- W04-W05 只负责持久预览页、VTK 场景/生命周期、STL/PCD/焊缝加载和既有焊缝工具条；工件管理页右侧详情栏的复用、重命名/删除操作入口和可选显隐由 [`14c-workpiece-preview-sidebar.md`](14c-workpiece-preview-sidebar.md)（W04C）独立交付。
- W04C 可以复用 W04 已发布的路径、加载和清场契约，但不得通过改动 VTK actor 或重新创建预览页来承接管理详情功能；详情数据和文件操作应经过共享 model/service 边界。
