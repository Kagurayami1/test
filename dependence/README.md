# newVisi 依赖引导器

本目录提供仓库本地、版本固定的 Windows x64 开发依赖。它负责检查、下载、校验、展开，以及按当前 Qt/MinGW ABI 构建 VTK；不负责最终安装包、硬件 SDK 或生产数据。

## 包含内容

| ID | 版本 | 用途 | 获取方式 |
| --- | --- | --- | --- |
| `qt` | 6.11.1 | Qt Widgets/OpenGL 编译 SDK | Qt 官方仓库归档 |
| `mingw` | 13.1.0 | 与 Qt 匹配的 C/C++ 工具链 | Qt 官方仓库归档 |
| `cmake` | 3.30.5 | 配置 VTK | Qt 官方工具归档 |
| `ninja` | 1.12.1 | 构建 VTK | Qt 官方工具归档 |
| `vtk` | 9.3.1 | 工件原生预览 | Kitware 源码归档，本机 Release SDK 构建 |
| `mujoco` | 3.10.0 | 可选真实仿真运行时 | Google DeepMind 官方 Windows 归档 |

版本、URL、哈希、安装探针和 VTK CMake 选项只在 [`dependencies.xml`](dependencies.xml) 中声明；[`dependencies.xsd`](dependencies.xsd) 限制清单结构。XML 不允许携带任意 shell 命令。

## 使用

在仓库根目录的 PowerShell 中运行：

```powershell
# 只检查仓库托管的依赖，不访问网络
.\dependence\bootstrap.ps1 -Action Status

# 安装全部依赖（包含可选 MuJoCo）
.\dependence\bootstrap.ps1 -Action Install

# 只准备编译链；vtk 会自动拉取 Qt、MinGW、CMake、Ninja
.\dependence\bootstrap.ps1 -Action Install -Dependency vtk

# 缓存已经预置时，禁止任何网络请求
.\dependence\bootstrap.ps1 -Action Install -Offline

# 安装后将环境加入当前 PowerShell 进程
. .\dependence\activate.ps1
```

依赖安装在 `dependence/.installed/`，下载、源码和 VTK 构建中间文件位于 `dependence/.cache/`。两者都不提交。脚本只把通过哈希与安装探针的展开目录移入最终位置；不完整的既有目录默认停止，显式 `-Force` 才会重建受管目录。

`Status` 只报告本目录管理的可重复环境，不把 `C:\Qt`、临时 `PATH` 或其他开发者机器状态误标为已准备。现有全局安装仍可继续通过原来的 qmake 环境变量使用。

## 构建项目

激活后可以继续使用原 qmake 工程，例如：

```powershell
New-Item -ItemType Directory -Force build-managed | Out-Null
Push-Location build-managed
& "$env:NEWVISI_QT_ROOT\bin\qmake.exe" ..\REMAKE\REMAKE.pro "CONFIG+=release"
mingw32-make -j8
Pop-Location
```

`activate.ps1` 设置：

- `NEWVISI_QT_ROOT`
- `NEWVISI_VTK_ROOT_RELEASE`
- `NEWVISI_VTK_ROOT_DEBUG`（沿用当前项目已验证的 Release VTK SDK 回退契约）
- `NEWVISI_MUJOCO_LIBRARY`（仅 MuJoCo 已安装时）
- Qt、MinGW、CMake、Ninja、VTK、MuJoCo 的进程级 `PATH`

## 约束和边界

- VTK 必须匹配 Qt 6.11.1 + MinGW 13.1.0 ABI，不能换成常见的 MSVC 预编译包。首次构建需要较长时间和约 1 GB 以上临时空间。
- MuJoCo 是可选运行时；缺少时应用继续明确显示“未接入”。它还需要 Microsoft VC++ 2015–2022 x64 Runtime，激活脚本只检测并提示，不静默安装系统组件。
- 仿真模型资产、工件 STL/PCD、旧项目 Python 环境和厂家硬件 SDK 不属于公共开发依赖。授权或私有内容应使用单独的本地清单/镜像。
- Qt DLL/插件的 `windeployqt`、VC Runtime 安装和干净目标机发布闭包仍属于 A04，不在本脚本中伪装成已经完成。
- 使用各依赖前仍须遵守 Qt、VTK、MuJoCo 等上游许可证；本脚本不会代表用户接受商业许可。

## 自测

```powershell
.\dependence\tests\Test-Bootstrap.ps1
```

自测不联网，覆盖清单/XSD、缓存归档哈希、损坏缓存拒绝、离线展开、重复执行幂等性和 DTD/XXE 拒绝。
