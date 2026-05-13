将机器人厂商提供的 Python 包、`.pyd`、`DLL`、配置等放在此目录下的子文件夹中，勿与相机 SDK 混放。  
**默认第一套**：`jaka/`（节卡 `jkrc`，与 `3d_reconstruction/rceshi` 一致），见 `jaka/README.md`。  
适配器通过 `welding_app.config.SDK_ROOT / "robots" / "<vendor>"` 定位。
