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
            text: "就绪"
            color: Theme.textSecondary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeSmall
        }
        
        Item { Layout.fillWidth: true }
        
        RowLayout {
            spacing: 15
            
            Text {
                text: "TCP: X: 123.45 Y: 67.89 Z: 200.00"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
            Text {
                text: "V: 0.0 cm/s"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
            Text {
                text: "v1.2.0"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
            }
        }
    }
}
