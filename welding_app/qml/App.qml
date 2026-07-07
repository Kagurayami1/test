import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Layouts 1.15
import theme 1.0
import "shell"

Window {
    id: mainWindow
    visible: true
    width: 1280
    height: 720
    title: "CypWeld (Demo Mode) Fusion"
    color: Theme.bgMain
    
    // Remove standard window frame if we want custom title bar to handle dragging
    flags: Qt.Window | Qt.FramelessWindowHint 

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        
        TitleBar {
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.headerHeight
        }
        
        MainToolbar {
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.toolbarHeight
        }
        
        PageRouter {
            Layout.fillWidth: true
            Layout.fillHeight: true
        }
        
        StatusBar {
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.statusBarHeight
        }
    }
}
