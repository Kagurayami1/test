# 图标资源

## 应用 Logo

| 文件 | 用途 |
| --- | --- |
| `logo3.png` | 原始横版 Logo（4134×863，仅作素材，启动时不加载） |
| `logo_app.png` | **软件标题栏 / 窗口图标**（已裁切留白，约 480×64） |

更换 `logo3.png` 后请用图像工具裁切导出 `logo_app.png`（建议高度约 64px，保留透明或深色底）。

程序通过 `config.APP_LOGO_PATH` 指向 `logo_app.png`，启动时只做缩放。

## 其它

导航与按钮图标为 SVG，由 `welding_app/widgets/icon_utils.py` 的 `themed_svg_icon` 渲染。
