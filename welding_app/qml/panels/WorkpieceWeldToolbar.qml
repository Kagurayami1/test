import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    color: Theme.bgToolbar
    border.color: Theme.borderColor
    border.width: 1

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 40
            Layout.leftMargin: 15
            Layout.rightMargin: 15
            spacing: 15

            RowLayout {
                spacing: 6

                Text {
                    text: "焊缝"
                    color: Theme.textSecondary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                }

                ComboBox {
                    Layout.preferredWidth: 300
                    Layout.preferredHeight: 28
                    model: workpieceBridge.selectedWeldCount > 0 ? ["全部焊缝", "第 1 条焊缝"] : ["未发现焊缝 sidecar"]
                    enabled: workpieceBridge.selectedWeldCount > 0
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                }
            }

            Item { Layout.fillWidth: true }

            WeldButton { text: "高亮设定"; onClicked: workpieceBridge.requestAction("highlight-weld") }
            WeldButton { text: "下一条"; onClicked: workpieceBridge.requestAction("next-weld") }
            WeldButton { text: "显示全部"; onClicked: workpieceBridge.requestAction("show-all-welds") }
            WeldButton { text: "隐藏"; onClicked: workpieceBridge.requestAction("hide-welds") }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            color: Theme.bgPanel
            border.color: Theme.borderColor
            border.width: 1

            Text {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: 15
                text: "关联模型及附件  " + workpieceBridge.selectedWeldSidecarName
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
                elide: Text.ElideRight
                width: parent.width - 30
            }
        }
    }

    component WeldButton: Rectangle {
        property string text: ""
        signal clicked()

        Layout.preferredWidth: Math.max(76, buttonText.implicitWidth + 20)
        Layout.preferredHeight: 28
        color: buttonMouse.containsMouse ? Theme.bgButtonHover : "transparent"
        border.color: Theme.borderLight
        border.width: 1
        radius: 3

        Text {
            id: buttonText
            anchors.centerIn: parent
            text: parent.text
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        MouseArea {
            id: buttonMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }
}
