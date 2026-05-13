# 节卡 JAKA `jkrc`（与 `3d_reconstruction/rceshi` 同款）

本目录应包含厂商提供的 **`jkrc.pyd`**（及随其发布的依赖 DLL，若有）。

来源参考：原联调工程 `3d_reconstruction/rceshi/package_app.bat` / `test_robot_camera.spec` 中从 `rceshi/sdk` 打包的文件。

后端类：`welding_app.backend.hardware.backends.rceshi_jaka_robot.RceshiJakaRobotBackend`（工厂 key：`rceshi_jaka`）。当前仅完成 **SDK 路径与导入**；`get_tcp_pose` / `move_joint_positions` 需在后续迭代中对接 `jkrc.RC(...)`（可参考 `3d_reconstruction/rceshi/robot_module.py`）。
