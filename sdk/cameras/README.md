将相机厂商提供的 Python 封装、`DLL`、标定文件等放在此目录下的子文件夹中。  
**默认第一套**：`vsensor/`（VSensor，与 `3d_reconstruction/rceshi` 一致），见 `vsensor/README.md`。  
适配器通过 `welding_app.config.SDK_ROOT / "cameras" / "<vendor>"` 定位。
