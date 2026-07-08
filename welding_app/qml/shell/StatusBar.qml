import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root
    height: Theme.statusBarHeight
    color: Theme.bgHeader
    
    Rectangle {
        width: parent.width
        height: 1
        color: Theme.borderColor
        anchors.top: parent.top
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        
        Text {
            text: logModel.latestStatusText
            color: Theme.textSecondary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeSmall
        }
        
        Item { Layout.fillWidth: true }
        
        RowLayout {
            spacing: 15
            
            Text {
                text: telemetryBridge.tcpText
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
            Text {
                text: telemetryBridge.electricText
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
            Text {
                text: telemetryBridge.currentStatusText
                color: Theme.statusGreen
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
            Text {
                text: appBridge.version
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
        }
    }
}
