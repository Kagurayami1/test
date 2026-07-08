import QtQuick 2.15
import QtQuick.Window 2.15
import theme 1.0
import "."

Window {
    id: mainWindow
    visible: true
    width: 1280
    height: 720
    title: appBridge.appName
    color: Theme.bgMain
    
    // Remove standard window frame if we want custom title bar to handle dragging
    flags: Qt.Window | Qt.FramelessWindowHint 

    AppContent {
        anchors.fill: parent
    }
}
