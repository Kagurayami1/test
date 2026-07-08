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
