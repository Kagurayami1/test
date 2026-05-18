# 标定文件

| 文件 | 说明 |
|------|------|
| `EHMatrix.txt` | 手眼矩阵 `T_E_C`（16 行数值，与 `3d_reconstruction/rceshi/EHMatrix.txt` 相同） |
| `point_cloud_overlay.json` | 仿真点云叠加可选微调，默认全 0/false |

TCP 末端标定 `tcp_calib.json` 在 `assets/jaka_A5/`，仅用于实机 TCP→仿真 IK，**不**用于点云叠加。

详见 [`docs/点云仿真叠加说明.md`](../../docs/点云仿真叠加说明.md)。
