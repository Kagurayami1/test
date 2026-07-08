import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root
    color: Theme.bgMain

    RowLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 10

        Rectangle {
            Layout.preferredWidth: 176
            Layout.fillHeight: true
            color: Theme.bgPanel
            border.color: Theme.borderColor
            radius: 4

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 8

                NavButton { text: "机器人"; active: true }
                NavButton { text: "相机"; active: true }
                Item { Layout.fillHeight: true }

                Text {
                    Layout.fillWidth: true
                    text: "状态来自 Bridge；未接入硬件时显示占位状态"
                    color: Theme.textMuted
                    wrapMode: Text.WordWrap
                    font.pixelSize: Theme.fontSizeSmall
                    font.family: Theme.fontFamily
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 58
                color: Theme.bgPanel
                border.color: Theme.borderColor
                radius: 4

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    spacing: 10

                    Text {
                        text: "设备管理"
                        color: "white"
                        font.pixelSize: 20
                        font.bold: true
                        font.family: Theme.fontFamily
                    }
                    Text {
                        Layout.fillWidth: true
                        text: "机器人、相机连接状态与常用设备动作"
                        color: Theme.textSecondary
                        elide: Text.ElideRight
                        font.pixelSize: Theme.fontSizeNormal
                        font.family: Theme.fontFamily
                    }
                    SmallButton { text: "刷新状态"; onClicked: deviceBridge.requestAction("refresh-devices") }
                }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: 4
                columnSpacing: 12
                rowSpacing: 12

                Repeater {
                    model: deviceSummaryModel
                    delegate: StatusCard {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 96
                        title: model.title
                        value: model.value
                        subtitle: model.subtitle
                        tone: model.tone
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 12

                DevicePanel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    title: "机器人连接"
                    subtitle: "设备类型与控制动作"
                    parameterModel: deviceBridge.robotParameterModel
                    actionTarget: "robot"
                }

                DevicePanel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    title: "相机连接"
                    subtitle: "相机索引、采集与参数入口"
                    parameterModel: deviceBridge.cameraParameterModel
                    actionTarget: "camera"
                }
            }
        }
    }

    component NavButton: Rectangle {
        property string text: ""
        property bool active: false

        Layout.fillWidth: true
        Layout.preferredHeight: 42
        color: active ? Theme.accentBlue : "transparent"
        border.color: active ? Theme.accentBlueLight : Theme.borderColor
        radius: 4

        Text {
            anchors.centerIn: parent
            text: parent.text
            color: active ? "white" : Theme.textPrimary
            font.pixelSize: Theme.fontSizeLarge
            font.family: Theme.fontFamily
        }
    }

    component StatusCard: Rectangle {
        property string title: ""
        property string value: ""
        property string subtitle: ""
        property string tone: "warn"

        color: Theme.bgPanel
        border.color: Theme.borderColor
        radius: 4

        RowLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 12

            Rectangle {
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                radius: 18
                color: tone === "ok" ? "#1b5e20" : "#4a3b12"
                Text {
                    anchors.centerIn: parent
                    text: tone === "ok" ? "✓" : "!"
                    color: tone === "ok" ? "#81c784" : "#ffca28"
                    font.bold: true
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Text { text: title; color: Theme.textSecondary; font.pixelSize: Theme.fontSizeNormal; font.family: Theme.fontFamily }
                Text { text: value; color: tone === "ok" ? Theme.statusGreen : Theme.statusYellow; font.pixelSize: 16; font.bold: true; font.family: Theme.fontFamily }
                Text { text: subtitle; color: Theme.textMuted; font.pixelSize: Theme.fontSizeSmall; elide: Text.ElideRight; font.family: Theme.fontFamily }
            }
        }
    }

    component DevicePanel: Rectangle {
        property string title: ""
        property string subtitle: ""
        property var parameterModel
        property string actionTarget: ""

        color: Theme.bgPanel
        border.color: Theme.borderColor
        radius: 4

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 14

            Text { text: title; color: "white"; font.pixelSize: 18; font.bold: true; font.family: Theme.fontFamily }
            Text { text: subtitle; color: Theme.textSecondary; font.pixelSize: Theme.fontSizeNormal; font.family: Theme.fontFamily }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: Theme.borderColor
            }

            Repeater {
                model: parameterModel
                delegate: RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text { Layout.preferredWidth: 92; text: model.label; color: Theme.textSecondary; horizontalAlignment: Text.AlignRight; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSizeNormal }
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 32
                        color: Theme.bgMain
                        border.color: Theme.borderColor
                        radius: 3
                        Text { anchors.verticalCenter: parent.verticalCenter; anchors.left: parent.left; anchors.leftMargin: 10; text: model.value; color: Theme.textPrimary; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSizeNormal }
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                text: "控制动作"
                color: "white"
                font.bold: true
                font.pixelSize: Theme.fontSizeLarge
                font.family: Theme.fontFamily
            }

            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 10
                rowSpacing: 10

                Repeater {
                    model: deviceBridge.deviceActionModel
                    delegate: ActionTile {
                        Layout.fillWidth: true
                        visible: model.target === actionTarget
                        title: model.title
                        subtitle: model.subtitle
                        tone: model.tone
                        onClicked: deviceBridge.requestAction(model.key)
                    }
                }
            }

            Item { Layout.fillHeight: true }
        }
    }

    component ActionTile: Rectangle {
        property string title: ""
        property string subtitle: ""
        property string tone: "neutral"
        signal clicked()

        Layout.preferredHeight: visible ? 70 : 0
        color: mouse.containsMouse ? Theme.bgButtonHover : Theme.bgMain
        border.color: tone === "warn" ? "#8a4b4b" : Theme.borderColor
        radius: 4

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 4
            Text { text: title; color: tone === "warn" ? "#ff8a80" : "white"; font.bold: true; font.pixelSize: Theme.fontSizeNormal; font.family: Theme.fontFamily }
            Text { text: subtitle; color: Theme.textSecondary; elide: Text.ElideRight; font.pixelSize: Theme.fontSizeSmall; font.family: Theme.fontFamily }
        }

        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }

    component SmallButton: Rectangle {
        property string text: ""
        signal clicked()

        Layout.preferredWidth: Math.max(76, label.implicitWidth + 22)
        Layout.preferredHeight: 32
        color: mouse.containsMouse ? Theme.bgButtonHover : "transparent"
        border.color: Theme.accentBlueLight
        radius: 3
        Text { id: label; anchors.centerIn: parent; text: parent.text; color: Theme.accentBlueLight; font.pixelSize: Theme.fontSizeNormal; font.family: Theme.fontFamily }
        MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: parent.clicked() }
    }
}
