# Todo：设备管理页

- ID：D01-D02
- 状态：`[~]`
- 依赖：S01-S03、C05-C06
- 旧项目：`DeviceManagementPage.qml`、`DeviceBridge`、旧 QWidget 硬件页
- 当前草稿：`REMAKE/devicemanagementpage.*`

## D01 界面与动态模型

交付：导航、状态卡、机器人/相机参数和动作卡；页面激活时读取设备状态。

验收：移除固定 IP、后端名和在线状态；离线、连接中、在线、失败、上电和使能映射有测试；离页停止页面轮询但不擅自断开共享会话。

## D02 安全动作

交付：连接/断开、上下电、使能/下使能、相机参数和采集，通过 C05 接口执行。

建议文件：`pages/device/DeviceManagementPage.*`、三个 Device Model、`DeviceController.*`。

验收：stub 覆盖成功、失败、超时、重复命令、顺序错误和退出取消；真实设备验证单独记录安全条件。
