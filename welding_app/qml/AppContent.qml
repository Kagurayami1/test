import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0
import "shell"

Rectangle {
    id: root
    objectName: "appContentRoot"

    readonly property bool globalParamsMenuOpen: globalParamsMenu.visible
    readonly property real globalParamsMenuX: globalParamsMenu.x
    readonly property real globalParamsMenuY: globalParamsMenu.y
    readonly property real globalParamsMenuWidth: globalParamsMenu.width
    readonly property real globalParamsMenuHeight: globalParamsMenu.height

    color: Theme.bgMain

    function openGlobalParamsMenu(x, y) {
        if (globalParamsMenu.visible) {
            globalParamsMenu.visible = false
            appBridge.notifyOverlayGeometryChanged()
            return
        }
        globalParamsMenu.x = Math.max(0, Math.min(x, root.width - globalParamsMenu.width))
        globalParamsMenu.y = Math.max(0, y + Theme.headerHeight)
        globalParamsMenu.visible = true
        appBridge.notifyOverlayGeometryChanged()
    }

    function closeGlobalParamsMenu() {
        if (!globalParamsMenu.visible) {
            return
        }
        globalParamsMenu.visible = false
        appBridge.notifyOverlayGeometryChanged()
    }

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
            onGlobalParamsMenuRequested: function(x, y) {
                root.openGlobalParamsMenu(x, y)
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

    MouseArea {
        anchors.fill: parent
        visible: globalParamsMenu.visible
        z: 900
        onClicked: root.closeGlobalParamsMenu()
    }

    Rectangle {
        id: globalParamsMenu
        width: 120
        height: globalParamsColumn.implicitHeight + 14
        visible: false
        z: 1000
        color: Theme.bgPanel
        border.color: Theme.borderLight
        border.width: 1
        radius: 3

        ColumnLayout {
            id: globalParamsColumn
            anchors.fill: parent
            anchors.margins: 7
            spacing: 0

            DropdownItem {
                text: "标定参数"
                iconText: "⊕"
                active: appBridge.currentPage === "global-params-calibration"
                onClicked: {
                    appBridge.switchPage("global-params-calibration")
                    root.closeGlobalParamsMenu()
                }
            }
            DropdownItem {
                text: "焊接参数"
                iconText: "⚙"
                active: appBridge.currentPage === "global-params-welding"
                onClicked: {
                    appBridge.switchPage("global-params-welding")
                    root.closeGlobalParamsMenu()
                }
            }
            DropdownItem {
                text: "系统参数"
                iconText: "▣"
                active: appBridge.currentPage === "global-params-system"
                onClicked: {
                    appBridge.switchPage("global-params-system")
                    root.closeGlobalParamsMenu()
                }
            }
            DropdownItem {
                text: "工件参数"
                iconText: "◈"
                active: appBridge.currentPage === "global-params-workpiece"
                onClicked: {
                    appBridge.switchPage("global-params-workpiece")
                    root.closeGlobalParamsMenu()
                }
            }
            DropdownItem {
                text: "安全参数"
                iconText: "▾"
                active: appBridge.currentPage === "global-params-security"
                onClicked: {
                    appBridge.switchPage("global-params-security")
                    root.closeGlobalParamsMenu()
                }
            }
        }
    }

    component DropdownItem: Rectangle {
        property string text: ""
        property string iconText: ""
        property bool active: false
        signal clicked()

        Layout.fillWidth: true
        Layout.preferredHeight: 34
        color: active ? Theme.accentBlue : (mouse.containsMouse ? Theme.bgButton : "transparent")
        radius: 3

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            spacing: 8

            Text {
                Layout.preferredWidth: 16
                text: iconText
                color: active ? Theme.accentBlueLight : Theme.textPrimary
                horizontalAlignment: Text.AlignHCenter
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeLarge
                font.bold: true
            }

            Text {
                Layout.fillWidth: true
                text: parent.parent.text
                color: active ? "white" : Theme.textPrimary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeNormal
                elide: Text.ElideRight
            }
        }

        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }
}
