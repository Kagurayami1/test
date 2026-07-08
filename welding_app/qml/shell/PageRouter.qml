import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0
import "../pages"

Rectangle {
    id: root
    color: Theme.bgMain

    TaskExecutionPage {
        anchors.fill: parent
        visible: appBridge.currentPage === "task-exec"
    }

    WorkpieceManagerPage {
        anchors.fill: parent
        visible: appBridge.currentPage === "workpiece-mgr"
    }

    DeviceManagementPage {
        anchors.fill: parent
        visible: appBridge.currentPage === "device-mgr"
    }

    GlobalParamsPage {
        anchors.fill: parent
        visible: appBridge.currentPage.indexOf("global-params") === 0
    }

    ProductionReportPage {
        anchors.fill: parent
        visible: appBridge.currentPage === "report"
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.bgMain
        visible: appBridge.currentPage !== "task-exec"
                 && appBridge.currentPage !== "workpiece-mgr"
                 && appBridge.currentPage !== "device-mgr"
                 && appBridge.currentPage.indexOf("global-params") !== 0
                 && appBridge.currentPage !== "report"

        ColumnLayout {
            anchors.centerIn: parent
            spacing: 12

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: appBridge.currentPageTitle
                color: Theme.borderLight
                font.family: Theme.fontFamily
                font.pixelSize: 24
                font.bold: true
            }

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "开发中"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeLarge
            }
        }
    }
}
