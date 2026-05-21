# 图标资源

## 应用 Logo

| 文件 | 用途 |
| --- | --- |
| `logo3.png` | 原始横版 Logo（4134×863，仅作素材，启动时不加载） |
| `logo_app.png` | **软件标题栏 / 窗口图标**（已裁切留白，约 480×64） |

更换 `logo3.png` 后请重新生成小图：

```powershell
conda activate qiyu
cd D:\qiyu\09RobotPlanningSim
python scripts\prepare_app_logo.py
```

程序通过 `config.APP_LOGO_PATH` 指向 `logo_app.png`，启动时只做缩放，不再运行时裁切。

## 其它

导航与按钮图标为 SVG，由 `welding_app/widgets/icon_utils.py` 的 `themed_svg_icon` 渲染。
