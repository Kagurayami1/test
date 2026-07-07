import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root
    
    property string text: "Action"
    property string iconSource: ""
    property bool isActive: false
    property color activeColor: Theme.statusGreen
    
    signal clicked()
    
    width: 56
    height: 50
    color: mouseArea.containsMouse ? Theme.bgButton : "transparent"
    border.color: mouseArea.containsMouse ? Theme.borderLight : "transparent"
    border.width: 1
    radius: 4
    
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 5
        spacing: 2
        
        ToolButton {
            Layout.alignment: Qt.AlignHCenter | Qt.AlignBottom
            Layout.preferredWidth: 20
            Layout.preferredHeight: 20
            icon.source: root.iconSource
            icon.color: root.isActive ? root.activeColor : Theme.textPrimary
            icon.width: 20
            icon.height: 20
            padding: 0
            background: Item {}
        }
        
        Text {
            Layout.alignment: Qt.AlignHCenter | Qt.AlignTop
            text: root.text
            color: root.isActive ? root.activeColor : Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeSmall
        }
    }
    
    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
