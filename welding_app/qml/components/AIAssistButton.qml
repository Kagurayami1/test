import QtQuick 2.15
import QtQuick.Shapes 1.15
import theme 1.0

Rectangle {
    id: control
    implicitWidth: mouseArea.containsMouse ? 85 : 32
    implicitHeight: 32
    radius: 16
    color: mouseArea.pressed ? "#444444" : (mouseArea.containsMouse ? "#333333" : "transparent")
    clip: true

    Behavior on implicitWidth {
        NumberAnimation {
            duration: 400
            easing.type: Easing.OutBack
        }
    }
    
    Behavior on color {
        ColorAnimation { duration: 400 }
    }
    
    scale: mouseArea.pressed ? 0.95 : 1.0
    Behavior on scale { NumberAnimation { duration: 100 } }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
    }

    Row {
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        height: 32
        
        Item {
            width: 32
            height: 32
            
            Item {
                width: 22
                height: 22
                anchors.centerIn: parent
                rotation: mouseArea.containsMouse ? -360 : 0
                
                Behavior on rotation {
                    NumberAnimation {
                        duration: 600
                        easing.type: Easing.OutBack
                    }
                }

                Shape {
                    width: 32
                    height: 32
                    anchors.centerIn: parent
                    scale: 22.0 / 32.0

                    ShapePath {
                        fillColor: mouseArea.containsMouse ? "#29B6F6" : "#FFFFFF"
                        strokeWidth: 0
                        Behavior on fillColor { ColorAnimation { duration: 400 } }
                        PathSvg { path: "M 3 9 L 15 2 L 15 16 L 3 23 Z" }
                    }
                    ShapePath {
                        fillColor: mouseArea.containsMouse ? "#0277BD" : "#CFD8DC"
                        strokeWidth: 0
                        Behavior on fillColor { ColorAnimation { duration: 400 } }
                        PathSvg { path: "M 3 23 L 15 16 L 15 30 Z" }
                    }
                    ShapePath {
                        fillColor: mouseArea.containsMouse ? "#0277BD" : "#CFD8DC"
                        strokeWidth: 0
                        Behavior on fillColor { ColorAnimation { duration: 400 } }
                        PathSvg { path: "M 29 9 L 17 16 L 17 2 Z" }
                    }
                    ShapePath {
                        fillColor: mouseArea.containsMouse ? "#29B6F6" : "#FFFFFF"
                        strokeWidth: 0
                        Behavior on fillColor { ColorAnimation { duration: 400 } }
                        PathSvg { path: "M 29 23 L 17 30 L 17 16 L 29 9 Z" }
                    }
                }
            }
        }
        
        Text {
            id: aiText
            text: "AI辅助"
            color: "#FFFFFF"
            font.pixelSize: 13
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
            
            property real xOffset: mouseArea.containsMouse ? 0 : -10
            transform: Translate { x: aiText.xOffset }
            opacity: mouseArea.containsMouse ? 1 : 0
            
            Behavior on xOffset {
                NumberAnimation { duration: 400 }
            }
            Behavior on opacity {
                NumberAnimation { duration: 300 }
            }
        }
    }
}
