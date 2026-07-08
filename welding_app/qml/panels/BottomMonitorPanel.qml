import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    property int activeTab: 0

    height: 200
    color: Theme.bgPanel
    border.color: Theme.borderColor
    border.width: 1

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 31
            color: Theme.bgToolbar
            border.color: Theme.borderColor
            border.width: 1

            Row {
                anchors.fill: parent
                spacing: 0

                TabButtonLite { index: 0; text: "运行日志" }
                TabButtonLite { index: 1; text: "报警信息" }
                TabButtonLite { index: 2; text: "IO状态监控" }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: Theme.bgPanel
                border.color: Theme.borderColor
                border.width: 1

                Loader {
                    anchors.fill: parent
                    sourceComponent: root.activeTab === 1 ? alarmView : root.activeTab === 2 ? ioDetailView : logView
                }
            }

            Rectangle {
                Layout.preferredWidth: 350
                Layout.fillHeight: true
                color: Theme.bgPanel
                border.color: Theme.borderColor
                border.width: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 14

                    IoLedRow { title: "输入信号"; prefix: "DI"; onMask: 23; titleColor: Theme.statusGreen }
                    IoLedRow { title: "输出信号"; prefix: "DO"; onMask: 0; titleColor: Theme.textSecondary }
                }
            }
        }
    }

    Component {
        id: logView

        ListView {
            anchors.fill: parent
            anchors.margins: 10
            model: logModel
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            delegate: Text {
                width: ListView.view.width
                height: 20
                text: line
                color: model.color
                font.family: "Consolas"
                font.pixelSize: Theme.fontSizeNormal
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
        }
    }

    Component {
        id: alarmView

        Column {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 6

            LogLine { message: "[10:30:12] [WARN] 焊机未接入，执行前需确认真实焊机状态"; color: Theme.statusYellow }
            LogLine { message: "[10:30:12] [ERROR] 局部相机未接入"; color: Theme.statusRed }
            LogLine { message: "[10:30:13] [INFO] 报警面板已连接 QML 占位数据"; color: Theme.textPrimary }
        }
    }

    Component {
        id: ioDetailView

        Column {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 10

            LogLine { message: "IO状态监控"; color: Theme.textPrimary }
            LogLine { message: "DI_01/DI_02/DI_03/DI_05: ON"; color: Theme.statusGreen }
            LogLine { message: "DO_01 - DO_08: OFF"; color: Theme.textSecondary }
        }
    }

    component TabButtonLite: Rectangle {
        property int index: 0
        property string text: ""

        width: 96
        height: 31
        color: root.activeTab === index ? Theme.bgPanel : Theme.bgToolbar
        border.color: Theme.borderColor
        border.width: 1

        Rectangle {
            anchors.top: parent.top
            width: parent.width
            height: root.activeTab === parent.index ? 2 : 0
            color: Theme.accentBlueLight
        }

        Text {
            anchors.centerIn: parent
            text: parent.text
            color: root.activeTab === parent.index ? "white" : Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.activeTab = parent.index
        }
    }

    component IoLedRow: ColumnLayout {
        property string title: ""
        property string prefix: "DI"
        property int onMask: 0
        property color titleColor: Theme.textPrimary

        Layout.fillWidth: true
        spacing: 5

        Text {
            text: parent.title
            color: parent.titleColor
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        GridLayout {
            Layout.fillWidth: true
            columns: 8
            rowSpacing: 4
            columnSpacing: 8

            Repeater {
                model: 8

                ColumnLayout {
                    spacing: 4

                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: 14
                        Layout.preferredHeight: 14
                        radius: 7
                        color: ((onMask >> index) & 1) ? Theme.statusGreen : Theme.bgInput
                        border.color: ((onMask >> index) & 1) ? Theme.statusGreen : Theme.borderColor
                    }

                    Text {
                        text: prefix + "_0" + (index + 1)
                        color: Theme.textSecondary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeSmall
                    }
                }
            }
        }
    }

    component LogLine: Text {
        property string message: ""

        text: message
        font.family: "Consolas"
        font.pixelSize: Theme.fontSizeNormal
        color: Theme.textPrimary
    }
}
