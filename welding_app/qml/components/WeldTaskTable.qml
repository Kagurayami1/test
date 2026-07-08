import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    color: Theme.bgPanel
    clip: true

    function statusColor(status) {
        if (status === "执行中")
            return Theme.accentBlueLight
        if (status === "已完成")
            return Theme.statusGreen
        if (status === "异常")
            return Theme.statusRed
        return Theme.textSecondary
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 28
            color: Theme.bgToolbar
            border.color: Theme.borderColor
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 6
                anchors.rightMargin: 6
                spacing: 0

                HeaderCell { text: "选择"; Layout.preferredWidth: 58 }
                HeaderCell { text: "编号"; Layout.preferredWidth: 70 }
                HeaderCell { text: "工艺/类型"; Layout.fillWidth: true }
                HeaderCell { text: "状态"; Layout.preferredWidth: 76 }
            }
        }

        ListView {
            id: listView
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: weldTaskModel
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            delegate: Rectangle {
                id: row

                width: listView.width
                height: 31
                color: active ? Theme.accentBlue : (hoverArea.containsMouse ? Theme.bgButton : Theme.bgPanel)
                border.color: Theme.borderColor
                border.width: 1

                MouseArea {
                    id: hoverArea
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.LeftButton
                    onClicked: taskExecutionBridge.selectTask(index)
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 6
                    anchors.rightMargin: 6
                    spacing: 0

                    CheckBox {
                        Layout.preferredWidth: 58
                        checked: selected
                        padding: 0
                        onToggled: taskExecutionBridge.setTaskSelected(index, checked)
                    }

                    TextCell {
                        text: seamId
                        Layout.preferredWidth: 70
                    }

                    TextCell {
                        text: processOrType
                        Layout.fillWidth: true
                    }

                    TextCell {
                        text: executionStatus
                        color: root.statusColor(executionStatus)
                        Layout.preferredWidth: 76
                    }
                }
            }
        }
    }

    component HeaderCell: Text {
        color: Theme.textSecondary
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSizeNormal
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component TextCell: Text {
        color: Theme.textPrimary
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSizeNormal
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
