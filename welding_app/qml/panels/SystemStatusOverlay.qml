import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    width: 180
    implicitHeight: statusColumn.implicitHeight + 20
    color: "#b31e1e1e"
    border.color: Theme.borderColor
    border.width: 1
    radius: 4

    function statusColor(value) {
        if (value === "正常" || value === "就绪" || value === "仿真就绪")
            return Theme.statusGreen
        if (value === "异常" || value === "连接失败")
            return Theme.statusRed
        if (value === "未接入" || value === "未连接" || value === "关闭")
            return Theme.textSecondary
        return Theme.accentBlueLight
    }

    Column {
        id: statusColumn
        anchors.fill: parent
        anchors.margins: 10
        spacing: 6

        Text {
            width: parent.width
            height: 22
            text: "系统状态"
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            font.bold: true
            verticalAlignment: Text.AlignVCenter
        }

        Rectangle {
            width: parent.width
            height: 1
            color: Theme.borderLight
        }

        StatusRow { name: "机器人"; value: telemetryBridge.robotStatus }
        StatusRow { name: "焊机"; value: telemetryBridge.welderStatus }
        StatusRow { name: "全局相机"; value: telemetryBridge.globalCameraStatus }
        StatusRow { name: "局部相机"; value: telemetryBridge.localCameraStatus }
        StatusRow { name: "清枪装置"; value: telemetryBridge.torchCleanerStatus }
        StatusRow { name: "气保压检测"; value: telemetryBridge.gasPressureStatus }
    }

    component StatusRow: RowLayout {
        property string name: ""
        property string value: ""

        width: statusColumn.width
        height: 18

        Text {
            text: parent.name
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            Layout.fillWidth: true
        }

        Text {
            text: parent.value
            color: root.statusColor(parent.value)
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            horizontalAlignment: Text.AlignRight
        }
    }
}
