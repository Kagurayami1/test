import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    width: 330
    height: 68
    color: "#b31e1e1e"
    border.color: Theme.borderColor
    border.width: 1
    radius: 4

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 5

        Text {
            text: telemetryBridge.tcpText
            color: Theme.textPrimary
            font.family: "Consolas"
            font.pixelSize: Theme.fontSizeSmall
            elide: Text.ElideRight
            Layout.fillWidth: true
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Text {
                text: telemetryBridge.electricText
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
                Layout.fillWidth: true
            }

            Text {
                text: "模拟/未接入"
                color: Theme.statusYellow
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
        }
    }
}
