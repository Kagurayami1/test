# 独立点云工件配准软件设计

## 目标

第一版新增一个独立软件，用于完成点云与工件 STL 模型的配准，并把配准后的工件位姿输出给当前焊接仿真软件显示。

新软件必须放在仓库根目录下的独立文件夹中，不修改当前焊接仿真软件的运行环境、依赖文件和核心模块。当前焊接仿真软件只读取配准结果，不承担点云配准计算。

新软件可以借鉴 `D:/gaoyubo/3d_reconstruction` 项目中的点云导入、STL/网格处理、Open3D/VTK 可视化、FPFH 粗配准、ICP/GICP 精配准、手眼矩阵和 TCP 位姿转换等实现思路，但不能直接把该项目的环境目录、构建产物、采集数据或大体积临时文件拷贝进当前仓库。

## 非目标

- 第一版不把配准 UI 嵌入现有焊接仿真 UI。
- 第一版不修改当前项目的 `environment.yml`、`requirements.txt`、`main.py` 或 `welding_app` 启动链路。
- 第一版不做实时双软件网络通信。
- 第一版不在仿真界面显示几十万点云。
- 第一版不自动修改 MuJoCo XML 文件。仿真界面运行时加载工件位姿配置。
- 第一版不把 `D:/gaoyubo/3d_reconstruction` 整体迁入本仓库。

## 目录边界

新增目录：

```text
workpiece_registration_app/
  README.md
  requirements.txt
  main.py
  registration_app/
    __init__.py
    main_window.py
    models.py
    config.py
    services/
      point_cloud_io.py
      stl_sampling.py
      coordinate_transform.py
      registration_pipeline.py
      result_exporter.py
    widgets/
      point_cloud_view.py
      registration_panel.py
      result_panel.py
  tests/
    test_coordinate_transform.py
    test_result_exporter.py
    test_registration_pipeline_smoke.py
```

该目录内部可以拥有自己的 `requirements.txt`，后续也可以加入自己的虚拟环境说明，但不把虚拟环境目录提交到仓库。

当前焊接软件只允许新增或保留一个很小的读取入口，用来读取配准软件导出的 JSON 结果并显示 STL。这个入口不能依赖 Open3D、VTK、PySide6 之外的新配准库；如果当前 UI 已经具备 STL 显示能力，则只复用已有显示能力。

## 两个软件的职责

### 点云工件配准软件

负责：

- 导入相机点云文件，支持 `.pcd` 和 `.ply`。
- 导入或选择 STL 工件模型。
- 读取手眼矩阵和机器人 TCP 位姿。
- 将点云转换到机器人基坐标系，也就是仿真坐标系约定的输入坐标系。
- 从 STL 表面采样点。
- 提供手动粗调功能，支持平移、旋转和重置。
- 执行自动粗配准。
- 执行 ICP 或 GICP 精配准。
- 展示配准过程：
  - 原始点云
  - STL 采样点
  - 手动或自动粗配准结果
  - 精配准结果
  - 最终 STL 叠加结果
- 输出质量指标：
  - `fitness`
  - `rmse_mm`
  - 点数
  - 配准耗时
- 用户确认后导出配准结果 JSON。

### 当前焊接仿真软件

负责：

- 加载配准结果 JSON。
- 校验 STL 路径、坐标系名称、4x4 矩阵、位姿字段。
- 将 STL 工件按配准结果显示到仿真界面。
- 支持清除已加载工件。
- 在运行日志中显示加载结果和配准误差。

当前焊接仿真软件不负责：

- 点云导入。
- STL 采样。
- 粗配准。
- ICP/GICP。
- 配准质量判断。

## 参考项目借鉴范围

参考项目：`D:/gaoyubo/3d_reconstruction`。

可借鉴内容：

- `recon_gui/core/config_loader.py` 的 `HANDEYE`、`POSES` 配置解析思路。
- `recon_gui/core/math_utils.py` 的齐次矩阵、XYZ 外旋欧拉角和旋转矩阵校验逻辑。
- `recon_gui/core/registration_service.py` 的点云初始对齐、GICP/ICP、多尺度配准和质量指标输出思路。
- `recon_gui/core/io_service.py` 的点云读取、单位转换和输出目录管理思路。
- `recon_gui/core/meshing_service.py` 的 STL/网格、点云采样和法线处理思路。
- `recon_gui/gui/vtk_view.py` 的 VTK 点云/STL 叠加显示思路。
- `recon_gui/gui/registration_tab.py` 中手动平移旋转、粗配准、精配准和矩阵显示的交互思路。

不可借鉴方式：

- 不复制 `.conda311`、`.venv`、`.conda_pkgs`、`build`、`dist`、`dataset_capture`、`log` 等环境、构建和数据目录。
- 不照搬大型 UI 文件。需要按新软件架构拆成服务层、模型层、界面层。
- 不把参考项目中的硬编码路径带入新软件。
- 不让参考项目成为运行时依赖。新软件应能独立运行。

## 数据协议

配准软件导出文件建议固定为：

```text
runtime/workpiece_registration/latest_workpiece_pose.json
```

也允许用户另存为其他路径。当前焊接软件可以从默认路径读取，也可以通过文件选择读取。

JSON 格式：

```json
{
  "schema_version": 1,
  "workpiece_id": "WPS-001",
  "workpiece_name": "sample_part",
  "stl_path": "D:/visiable-weld-robot/assets/workpieces/sample_part.stl",
  "frame": "robot_base",
  "transform_4x4": [
    [1.0, 0.0, 0.0, 120.5],
    [0.0, 1.0, 0.0, -35.2],
    [0.0, 0.0, 1.0, 280.0],
    [0.0, 0.0, 0.0, 1.0]
  ],
  "pos_mm": [120.5, -35.2, 280.0],
  "quat_wxyz": [1.0, 0.0, 0.0, 0.0],
  "registration": {
    "coarse_method": "fpfh_ransac",
    "fine_method": "icp_point_to_plane",
    "fitness": 0.82,
    "rmse_mm": 0.68,
    "source_point_count": 370000,
    "sampled_stl_point_count": 80000,
    "duration_ms": 4200
  },
  "created_at": "2026-06-02T16:20:00+08:00"
}
```

坐标约定：

- `frame` 第一版只接受 `robot_base`。
- 长度单位为毫米。
- `transform_4x4` 表示 STL 模型坐标系到机器人基坐标系的刚体变换。
- 当前焊接仿真软件读取后根据自己的渲染接口转换为 MuJoCo 或 3D 视图需要的 `pos/quat`。

## 第一版用户流程

1. 用户打开独立配准软件。
2. 用户导入点云。
3. 用户选择 STL 工件模型。
4. 用户加载手眼矩阵和 TCP 位姿，或从已有配置中读取。
5. 软件显示转换到机器人基坐标系后的点云。
6. 用户点击粗配准，查看粗配准结果。
7. 用户点击精配准，查看 ICP/GICP 结果和误差。
8. 用户确认结果。
9. 软件导出 `latest_workpiece_pose.json`。
10. 用户回到当前焊接仿真软件，点击加载配准工件。
11. 仿真界面显示正确摆放的 STL 工件。

## 错误处理

配准软件需要明确报错：

- 点云为空或读取失败。
- STL 文件不存在或采样失败。
- 手眼矩阵不是合法 4x4 齐次矩阵。
- TCP 位姿缺失，或单位不是毫米/角度制约定。
- 粗配准失败。
- 精配准质量过低。
- 导出路径不可写。

当前焊接软件需要明确报错：

- JSON 文件不存在。
- JSON 字段缺失或版本不支持。
- STL 文件不存在。
- `frame` 不是 `robot_base`。
- 矩阵不是合法刚体变换。
- STL 加载失败。

## 测试策略

独立配准软件：

- 坐标转换单元测试。
- STL 采样 smoke test。
- JSON 导出和读取测试。
- 使用小点云和简单 STL 做配准 smoke test。

当前焊接仿真软件：

- JSON 解析测试。
- 合法/非法矩阵校验测试。
- STL 路径缺失测试。
- 加载入口 smoke test。

## 实施顺序

第一阶段只做离线闭环：

1. 建立 `workpiece_registration_app/` 独立目录。
2. 实现导入点云、导入 STL、STL 采样和 3D 预览。
3. 实现手动粗调、自动粗配准和 ICP 精配准。
4. 实现结果 JSON 导出。
5. 在当前焊接仿真软件增加最小 JSON 加载入口。

第二阶段再接硬件：

1. 从现有相机采集流程导入点云。
2. 从机器人读取 TCP 位姿。
3. 从统一配置读取手眼矩阵。

第三阶段再考虑自动联动：

1. 配准软件导出后通知当前焊接软件刷新。
2. 或增加本地 HTTP 接口。

## 架构约束

- 独立配准软件不得修改当前焊接仿真软件的 Python 环境文件。
- 独立配准软件不得把 Open3D/VTK 配准逻辑散落到 `welding_app` 中。
- 当前焊接仿真软件只消费结果，不知道配准细节。
- 两个软件之间通过稳定 JSON 协议连接。
- 所有运行时输出放在 `runtime/workpiece_registration/` 下。
- 不提交采集点云、虚拟环境、构建产物和大体积临时文件。
