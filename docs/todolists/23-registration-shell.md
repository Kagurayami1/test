# Todo：工件配准独立主窗口

- ID：X01
- 状态：`[ ]`
- 依赖：B02、B04
- 旧项目：`workpiece_registration_app/registration_app/main_window.py`

交付：独立可执行程序、无边框标题栏、自有应用生命周期和主布局；不嵌入焊接主窗口。

建议文件：独立 target、`registration/RegistrationMainWindow.*`、`RegistrationTitleBar.*`。

验收：独立启动/关闭、窗口控制和三块主布局与旧工具一致；不依赖主窗口私有服务。
