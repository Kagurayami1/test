import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root
    height: Theme.headerHeight
    color: Theme.bgHeader
    
    Rectangle {
        width: parent.width
        height: 1
        color: Theme.borderColor
        anchors.bottom: parent.bottom
    }

    // Window dragging
    MouseArea {
        anchors.fill: parent
        property point clickPos: "0,0"
        onPressed: {
            clickPos = Qt.point(mouse.x, mouse.y)
        }
        onPositionChanged: {
            var delta = Qt.point(mouse.x - clickPos.x, mouse.y - clickPos.y)
            Window.window.x += delta.x
            Window.window.y += delta.y
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        spacing: 15
        
        RowLayout {
            spacing: 10
            Image {
                source: "file:///d:/QHY/visiable-weld-robot/resources/icons/logo_app.png"
                Layout.preferredHeight: 18
                fillMode: Image.PreserveAspectFit
            }
            Text {
                text: "邦普工业自动化焊接执行软件"
                color: Theme.textPrimary
                font.family: Theme.fontFamily
                font.bold: true
                font.pixelSize: Theme.fontSizeNormal
            }
        }
        
        Item { Layout.fillWidth: true }
        
        RowLayout {
            spacing: 15
            
            Text {
                text: "当前用户: admin"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeNormal
            }
            Text {
                text: "2026-07-06 14:57:45"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeNormal
            }
            
            RowLayout {
                spacing: 10
                Layout.leftMargin: 10
                
                // Window controls (minimize, maximize, close)
                ToolButton { 
                    icon.source: "file:///d:/QHY/visiable-weld-robot/resources/icons/window_minimize.svg" 
                    icon.color: hovered ? Theme.textPrimary : Theme.textSecondary
                    icon.width: 12
                    icon.height: 12
                    padding: 5
                    background: Item {}
                    onClicked: Window.window.showMinimized()
                }
                ToolButton { 
                    icon.source: "file:///d:/QHY/visiable-weld-robot/resources/icons/window_maximize.svg" 
                    icon.color: hovered ? Theme.textPrimary : Theme.textSecondary
                    icon.width: 12
                    icon.height: 12
                    padding: 5
                    background: Item {}
                    onClicked: {
                        if (Window.window.visibility === Window.Maximized)
                            Window.window.showNormal()
                        else
                            Window.window.showMaximized()
                    }
                }
                ToolButton { 
                    icon.source: "file:///d:/QHY/visiable-weld-robot/resources/icons/window_close.svg" 
                    icon.color: hovered ? Theme.textPrimary : Theme.textSecondary
                    icon.width: 12
                    icon.height: 12
                    padding: 5
                    background: Item {}
                    onClicked: Qt.quit()
                }
            }
        }
    }
}
