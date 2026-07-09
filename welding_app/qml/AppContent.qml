import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0
import "shell"

Rectangle {
    id: root
    color: Theme.bgMain

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        TitleBar {
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.headerHeight
        }

        MainToolbar {
            id: mainToolbar
            Layout.fillWidth: true
            Layout.preferredHeight: Theme.toolbarHeight
            z: 100

            onGlobalParamsMenuRequested: function(menuX, menuY) {
                globalParamsMenu.toggleAt(mainToolbar.x + menuX,
                                          mainToolbar.y + menuY)
            }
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

    GlobalParamsMenu {
        id: globalParamsMenu
    }
}
