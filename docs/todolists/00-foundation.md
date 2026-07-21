# Todo：基线与工程骨架

- ID：B00-B04
- 状态：`[x]`
- 依赖：组内按编号递进
- 旧项目：`D:\QHY\visiable-weld-robot`
- 新项目：`D:\QHY\newVisi\REMAKE`

## B00 `[x]` 冻结迁移基线

交付：旧项目入口、界面、动态数据、演示数据、真实后端和独立工具的可复核对照清单。

验收：

- [x] 保存主窗口、五个主页面、工件大预览和独立工具的基准截图/录屏索引。
- [x] 记录每个按钮当前属于有效、演示、未接入或已移除。
- [x] 完成代码级页面和能力清点。
- [x] 同时记录旧项目 HEAD 与未提交差异范围。

证据：[`../baseline/legacy-baseline.md`](../baseline/legacy-baseline.md)。旧配准入口因当前环境缺少 `open3d` 无法启动，基线保留真实失败记录，没有伪造截图。

## B01 `[x]` 整理 Qt 工程与唯一源目录

交付：确定 `REMAKE/` 为唯一构建源，消除根目录与 `REMAKE/` 的重复 `.ui` 边界。

验收：

- [x] 从零配置并编译 Debug/Release。
- [x] 工程只引用规范源文件。
- [x] 忽略 build、Qt Creator 用户配置、生成文件和运行缓存。
- [x] 类型和文件逐步改为 PascalCase，不做无关批量重命名。

## B02 `[x]` 建立应用上下文与共享契约

建议文件：

- `app/AppContext.h/.cpp`
- `models/PageId.h`
- `models/OperationResult.h`
- `services/ResourceLocator.h/.cpp`
- `services/AppLogService.h/.cpp`
- `services/TaskExecutor.h/.cpp`

验收：资源、日志、后台任务和错误结果有最小测试；运行代码不存在旧仓库绝对路径。

## B03 `[x]` 建立按需页面注册与激活协议

建议文件：

- `shell/PageRegistry.h/.cpp`
- `shell/PageDescriptor.h`
- `shell/IPageLifecycle.h`

验收：

- [x] 未访问页面不会构造。
- [x] 首次访问只构造一次。
- [x] 激活/停用顺序可测试。
- [x] 页面在激活时加载自己的目录、模型或参数。
- [x] 未知 PageId 有可见错误反馈。

任务页在首次激活时读取显式 demo 模型清单；其他页面的目录、参数和报表加载仍由它们各自的页面 Todo 实施，不回填到 `MainWindow`。

## B04 `[x]` 建立测试与视觉对照入口

建议文件：`tests/` Qt Test 工程、`resources/demo/` 显式演示夹具、固定尺寸截图工具。

验收：应用启动、页面注册、资源定位三个基础测试通过；截图和测试输出不写入源目录。
