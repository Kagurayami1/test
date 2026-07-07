import QtQuick 2.15
import theme 1.0

Rectangle {
    id: root
    color: Theme.bgMain
    
    // Placeholder for the main work area (P3 task execution main workbench)
    Text {
        anchors.centerIn: parent
        text: "待开发: 任务执行主工作台"
        color: Theme.borderLight
        font.family: Theme.fontFamily
        font.pixelSize: 24
        font.bold: true
    }
}
