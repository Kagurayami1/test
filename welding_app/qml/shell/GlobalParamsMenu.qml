import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root
    objectName: "globalParamsMenu"

    property bool hybridViewportOverlay: visible
    property int hybridViewportOverlayMargin: 2
    readonly property bool opened: visible

    width: 120
    height: menuColumn.implicitHeight + 14
    visible: false
    color: Theme.bgPanel
    border.color: Theme.borderLight
    border.width: 1
    radius: 3
    z: 1000

    function toggleAt(targetX, targetY) {
        if (visible) {
            close()
            return
        }
        x = targetX
        y = targetY
        visible = true
    }

    function close() {
        visible = false
    }

    onVisibleChanged: appBridge.notifyOverlayGeometryChanged()

    Connections {
        target: appBridge

        function onCurrentPageChanged() {
            root.close()
        }
    }

    Shortcut {
        sequence: "Escape"
        enabled: root.visible
        onActivated: root.close()
    }

    ColumnLayout {
        id: menuColumn
        anchors.fill: parent
        anchors.margins: 7
        spacing: 0

        MenuItem {
            text: "标定参数"
            iconText: "⊕"
            active: appBridge.currentPage === "global-params-calibration"
            onClicked: root.activatePage("global-params-calibration")
        }
        MenuItem {
            text: "焊接参数"
            iconText: "⚙"
            active: appBridge.currentPage === "global-params-welding"
            onClicked: root.activatePage("global-params-welding")
        }
        MenuItem {
            text: "系统参数"
            iconText: "▣"
            active: appBridge.currentPage === "global-params-system"
            onClicked: root.activatePage("global-params-system")
        }
        MenuItem {
            text: "工件参数"
            iconText: "◈"
            active: appBridge.currentPage === "global-params-workpiece"
            onClicked: root.activatePage("global-params-workpiece")
        }
        MenuItem {
            text: "安全参数"
            iconText: "▾"
            active: appBridge.currentPage === "global-params-security"
            onClicked: root.activatePage("global-params-security")
        }
    }

    function activatePage(pageKey) {
        appBridge.switchPage(pageKey)
        close()
    }

    component MenuItem: Rectangle {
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
