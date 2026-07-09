import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root
    objectName: "mainToolbar"

    signal globalParamsMenuRequested(real menuX, real menuY)

    height: Theme.toolbarHeight
    color: Theme.bgToolbar

    function openGlobalParamsMenu(anchorItem) {
        var pos = anchorItem.mapToItem(root, 0, 0)
        root.globalParamsMenuRequested(pos.x - 8, root.height - 2)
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
                objectName: "globalParamsAction"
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

}
