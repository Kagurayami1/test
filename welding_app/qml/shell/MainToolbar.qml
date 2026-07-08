import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root
    objectName: "mainToolbar"

    readonly property bool globalParamsMenuOpen: globalParamsMenu.opened
    readonly property real globalParamsMenuX: globalParamsMenu.x
    readonly property real globalParamsMenuY: globalParamsMenu.y
    readonly property real globalParamsMenuWidth: globalParamsMenu.width
    readonly property real globalParamsMenuHeight: globalParamsMenu.height

    height: Theme.toolbarHeight
    color: Theme.bgToolbar

    function openGlobalParamsMenu(anchorItem) {
        if (globalParamsMenu.opened) {
            globalParamsMenu.close()
            return
        }
        var pos = anchorItem.mapToItem(root, 0, 0)
        globalParamsMenu.x = pos.x - 8
        globalParamsMenu.y = root.height - 2
        globalParamsMenu.open()
    }
    
    Rectangle {
        width: parent.width
        height: 1
        color: Theme.borderColor
        anchors.bottom: parent.bottom
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        spacing: 10
        
        // Helper component for dividers
        Component {
            id: divider
            Rectangle {
                width: 1
                height: 40
                color: Theme.borderColor
                Layout.alignment: Qt.AlignVCenter
            }
        }
        
        ToolbarGroup {
            ToolbarAction {
                text: "文件"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/folder_open.svg"
            }
            ToolbarAction {
                text: "打开"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/folder_open.svg"
            }
            ToolbarAction {
                text: "导入工件"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/file_import.svg"
            }
            ToolbarAction {
                text: "工件管理"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/工件管理.svg"
                isActive: appBridge.currentPage === "workpiece-mgr"
                onClicked: appBridge.switchPage("workpiece-mgr")
            }
            ToolbarAction {
                text: "任务执行"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/任务执行.svg"
                isActive: appBridge.currentPage === "task-exec"
                activeColor: Theme.accentBlue
                onClicked: appBridge.switchPage("task-exec")
            }
        }
        
        Loader { sourceComponent: divider }
        
        ToolbarGroup {
            ToolbarAction {
                text: "回原点"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/house.svg"
            }
            ToolbarAction {
                text: "焊机"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/robot.svg"
                isActive: appBridge.currentPage === "device-mgr"
                activeColor: Theme.accentBlue
                onClicked: appBridge.switchPage("device-mgr")
            }
            ToolbarAction {
                text: "初定位"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/crosshairs.svg"
            }
            ToolbarAction {
                text: "寻缝器"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/magnifying_glass.svg"
            }
            ToolbarAction {
                text: "伺服状态"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/circle_check.svg"
                isActive: true
            }
        }
        
        Loader { sourceComponent: divider }
        
        ToolbarGroup {
            ToolbarAction {
                text: "点云重建"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/cubes.svg"
            }
            ToolbarAction {
                text: "端部自动图"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/route.svg"
            }
        }
        
        Loader { sourceComponent: divider }
        
        ToolbarGroup {
            ToolbarAction {
                text: "PLC过程"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/microchip.svg"
            }
            ToolbarAction {
                text: "全局参数⌄"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/参数设置.svg"
                isActive: appBridge.currentPage.indexOf("global-params") === 0
                activeColor: Theme.accentBlue
                onClicked: root.openGlobalParamsMenu(this)
            }
            ToolbarAction {
                text: "偏移补偿"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/ruler.svg"
            }
            ToolbarAction {
                text: "离线编程"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/code.svg"
            }
        }
        
        Loader { sourceComponent: divider }
        
        ToolbarGroup {
            ToolbarAction {
                text: "帮助"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/circle_question.svg"
            }
            ToolbarAction {
                text: "生产报表"
                iconSource: "file:///d:/QHY/visiable-weld-robot/resources/icons/生产报表.svg"
                isActive: appBridge.currentPage === "report"
                activeColor: Theme.accentBlue
                onClicked: appBridge.switchPage("report")
            }
        }
        
        Item { Layout.fillWidth: true } // Spacer
    }

    Popup {
        id: globalParamsMenu
        width: 120
        height: globalParamsColumn.implicitHeight + 14
        modal: false
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        padding: 0
        z: 1000
        onOpenedChanged: appBridge.notifyOverlayGeometryChanged()

        background: Rectangle {
            color: Theme.bgPanel
            border.color: Theme.borderLight
            border.width: 1
            radius: 3
        }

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
                    globalParamsMenu.close()
                }
            }
            DropdownItem {
                text: "焊接参数"
                iconText: "⚙"
                active: appBridge.currentPage === "global-params-welding"
                onClicked: {
                    appBridge.switchPage("global-params-welding")
                    globalParamsMenu.close()
                }
            }
            DropdownItem {
                text: "系统参数"
                iconText: "▣"
                active: appBridge.currentPage === "global-params-system"
                onClicked: {
                    appBridge.switchPage("global-params-system")
                    globalParamsMenu.close()
                }
            }
            DropdownItem {
                text: "工件参数"
                iconText: "◈"
                active: appBridge.currentPage === "global-params-workpiece"
                onClicked: {
                    appBridge.switchPage("global-params-workpiece")
                    globalParamsMenu.close()
                }
            }
            DropdownItem {
                text: "安全参数"
                iconText: "▾"
                active: appBridge.currentPage === "global-params-security"
                onClicked: {
                    appBridge.switchPage("global-params-security")
                    globalParamsMenu.close()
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
