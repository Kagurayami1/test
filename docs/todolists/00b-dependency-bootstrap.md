# Todo：可重复依赖引导

- ID：B05
- 状态：`[~]`
- 依赖：B01、B04
- 范围：Windows x64 开发环境依赖的检查、获取、校验、展开、VTK 构建与进程级激活

## 当前事实

- 编译基线固定为 Qt 6.11.1、MinGW 13.1.0、CMake 3.30.5、Ninja 1.12.1。
- VTK 9.3.1 必须按 Qt 6 + MinGW ABI 构建，不能使用常见的 MSVC 预编译 SDK；现有 Debug 工程也沿用已验证的 Release VTK SDK 回退契约。
- MuJoCo 3.10.0 由 `QLibrary` 动态加载，是可选真实运行时；缺失时应用必须继续明确显示未接入。
- 厂家硬件 SDK、仿真模型资产、工件数据和旧项目 Python 环境不是公共编译依赖。

## 交付

- `dependence/dependencies.xml`：固定版本、HTTPS 上游、哈希、安装位置、探针和 VTK CMake 选项。
- `dependence/dependencies.xsd`：限制清单结构，XML 不承载任意命令。
- `dependence/bootstrap.ps1`：状态检查、依赖递归、缓存、离线模式、哈希校验、安全展开、原子落盘、并发锁和 VTK 构建。
- `dependence/activate.ps1`：仅为当前 PowerShell 设置 Qt/MinGW/VTK/MuJoCo 环境。
- `dependence/tests/Test-Bootstrap.ps1`：无外部测试框架的离线最小回归。

## 验收

- [x] 清单锁定 Qt、MinGW、CMake、Ninja、VTK 和 MuJoCo 的当前版本，不使用 `latest`/`main`。
- [x] `Validate`/`Status` 不联网、不修改安装目录，并能明确区分必需项与可选项。
- [x] 下载先进入缓存，哈希通过后才展开；归档路径穿越、DTD/XXE、不完整目标和并发写入均有保护。
- [x] 重复执行对已通过探针的依赖保持幂等；缓存可用时支持 `-Offline`。
- [x] VTK 配置保持当前 Qt 6.11.1 + MinGW 13.1.0、共享库、选定模块和 Sequential SMP 契约。
- [x] 激活脚本设置 qmake/编译/VTK 路径；MuJoCo 缺失时不伪造真实后端，并提示其 VC++ Runtime 前置条件。
- [ ] 从空 `dependence/.installed` 完成一次真实联网全量安装、VTK 构建，以及 Debug/Release qmake 构建。
- [ ] 使用托管 MuJoCo 包完成真实 Windows 启动/仿真专项，并记录 VC++ Runtime 检测结果。

## 非范围

- Qt DLL/插件、`windeployqt`、VC++ Runtime 安装、安装包和干净目标机发布闭包归 A04。
- 不自动下载或接受许可证受限的厂家 SDK、私有模型和生产工件数据。
- 不改变 VTK RenderWindow、MuJoCo/OpenGL profile 或页面生命周期。

## 当前验证

- `bootstrap.ps1 -Action Validate`：通过。
- `bootstrap.ps1 -Action Status`：通过，当前仓库托管目录为空时准确报告 5 个必需缺项和可选 MuJoCo 缺项。
- `tests/Test-Bootstrap.ps1`：5 passed，覆盖 XSD/清单、离线缓存安装、损坏哈希拒绝、展开、幂等和 DTD/XXE 拒绝。
- 使用现有已验证 SDK 的 Debug/Release qmake 配置：通过；本次未执行编译。

当前未执行数百 MB 下载和 VTK 全量重编，因此 B05 保持部分完成。
