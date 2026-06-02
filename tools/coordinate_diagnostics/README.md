# 坐标链路诊断工具

这个文件夹是一个可独立删除的诊断工具，用来排查：

```text
相机坐标系 -> 机器人基坐标系 -> 仿真坐标系
```

之间的转换是否存在约定错误。

如果以后不需要这个工具，直接删除整个目录即可：

```text
tools/coordinate_diagnostics/
```

不会影响当前焊接仿真软件的主代码。

## 为什么需要它

手眼标定完成后，理论上应该可以通过手眼矩阵把相机点云转换到机器人坐标系：

```text
P_B = T_B_E @ T_E_C @ P_C
```

但实际工程里常见的问题是：

- 手眼矩阵到底是 `T_E_C`，还是反过来的 `T_C_E`
- 机器人 TCP 的 `Rx/Ry/Rz` 是度还是弧度
- `Rx/Ry/Rz` 是不是当前代码理解的 `Rz @ Ry @ Rx`
- 相机 SDK 输出的点云坐标系，是否和手眼标定时使用的相机坐标系一致
- 点云或 STL 看起来位置对了，但方向存在固定角度偏差

这个工具不会直接修改仿真显示，而是把多种可能的坐标链路都算一遍，用真实参考点误差来判断哪一种解释最合理。

## 输入数据

需要准备两组一一对应的点：

1. 相机坐标系下的点，单位 mm
2. 机器人基坐标系下对应的真实点，单位 mm

建议选择工件上容易确认的物理点，例如：

- 孔中心
- 工件角点
- 标定板角点
- 已知 TCP 能触碰到的位置点

相机点 CSV 示例：

```text
x,y,z
12.3,45.6,789.0
20.0,50.0,790.0
```

机器人基坐标参考点 CSV 示例：

```text
x,y,z
123.0,456.0,789.0
130.0,460.0,790.0
```

两个 CSV 文件的点数必须相同，并且每一行按顺序一一对应。

## 运行命令

在项目根目录运行：

```powershell
D:\Miniconda\envs\robot-planning-sim\python.exe -m tools.coordinate_diagnostics.main `
  --handeye assets\calibration\EHMatrix.txt `
  --tcp "x,y,z,rx,ry,rz" `
  --camera-points path\to\camera_points.csv `
  --base-points path\to\base_points.csv `
  --output-json runtime\coordinate_diagnosis_report.json
```

其中：

- `--handeye`：手眼矩阵文件，通常是 `assets\calibration\EHMatrix.txt`
- `--tcp`：采集点云时刻的机器人原始 TCP 位姿，格式为 `x,y,z,rx,ry,rz`
- `--camera-points`：相机坐标系下的点
- `--base-points`：机器人基坐标系下的真实参考点
- `--output-json`：可选，保存完整诊断报告

注意：`--tcp` 必须使用和点云采集同一时刻的 TCP。

## 工具会比较什么

工具会自动比较多种候选坐标链路，例如：

```text
T_B_E @ T_E_C @ P_C
T_B_E @ inv(T_E_C) @ P_C
```

以及：

- TCP 姿态按度解释
- TCP 姿态按弧度解释
- TCP 只使用平移，不使用姿态
- 相机局部绕 Z 轴旋转 `+90°`
- 相机局部绕 Z 轴旋转 `-90°`
- 相机局部绕 Z 轴旋转 `180°`
- 相机 X/Y/Z 轴翻转

每一种候选都会计算：

- RMSE 平均误差
- 最大误差
- 对应的 4x4 变换矩阵

## 怎么看结果

命令行会输出类似：

```text
Coordinate chain diagnosis
Best: tcp_xyz_extrinsic_deg @ handeye
RMSE: 0.123456 mm

Top candidates:
rank       rmse_mm        max_mm  name
   1      0.123456      0.300000  tcp_xyz_extrinsic_deg @ handeye
   2     15.400000     22.100000  tcp_xyz_extrinsic_deg @ inv(handeye)
```

判断方式：

- 如果 `handeye` 胜出，说明当前手眼矩阵方向大概率正确
- 如果 `inv(handeye)` 胜出，说明手眼矩阵语义可能用反了
- 如果 `camera_yaw_90` 或 `camera_yaw_-90` 胜出，说明相机 SDK 点云坐标系可能和标定时的相机坐标系差了一个固定旋转
- 如果 `tcp_xyz_extrinsic_rad` 胜出，说明 TCP 姿态单位可能被当错了
- 如果 `tcp_translation_only` 胜出，说明当前 TCP 姿态解释可能严重不可信，需要重点检查机器人姿态格式

## 建议使用流程

1. 固定机器人和工件位置，采集一帧点云。
2. 记录采集时刻的原始 TCP 位姿。
3. 在点云里选 3 到 6 个清晰特征点，保存为 `camera_points.csv`。
4. 用机器人或测量方式得到这些点在机器人基坐标系下的位置，保存为 `base_points.csv`。
5. 运行诊断工具。
6. 查看误差最小的候选链路。
7. 根据结果再决定是否修改主程序里的坐标转换，而不是继续手动调角度。
