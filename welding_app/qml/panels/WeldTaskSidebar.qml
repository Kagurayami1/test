import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0
import "../components"

Rectangle {
    id: root

    width: Theme.sidebarWidth
    color: Theme.bgPanel
    border.color: Theme.borderColor
    border.width: 1

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 74
            color: Theme.bgPanel
            border.color: Theme.borderColor
            border.width: 1

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 5

                SelectorRow { label: "工件:"; value: taskExecutionBridge.currentWorkpiece }
                SelectorRow { label: "焊缝组:"; value: taskExecutionBridge.currentSeamGroup }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            color: Theme.bgToolbar
            border.color: Theme.borderColor
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10

                Text {
                    text: "焊缝任务列表"
                    color: Theme.textPrimary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                    font.bold: true
                    Layout.fillWidth: true
                }

                Text { text: "↻"; color: Theme.textSecondary; font.pixelSize: 14 }
                Text { text: "▶"; color: Theme.textSecondary; font.pixelSize: 13 }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            color: Theme.bgPanel
            border.color: Theme.borderColor
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 12

                ToolGlyph { text: "+" }
                ToolGlyph { text: "↑" }
                ToolGlyph { text: "↓" }
                ToolGlyph { text: "⧉" }
                ToolGlyph { text: "×" }
                ToolGlyph { text: "☷" }
                Item { Layout.fillWidth: true }
            }
        }

        WeldTaskTable {
            Layout.fillWidth: true
            Layout.fillHeight: true
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 86
            color: Theme.bgToolbar
            border.color: Theme.borderColor
            border.width: 1

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 6

                RowLayout {
                    Layout.fillWidth: true

                    Text {
                        text: taskExecutionBridge.selectedSummary
                        color: Theme.textPrimary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeSmall
                        Layout.fillWidth: true
                    }

                    Text {
                        text: taskExecutionBridge.selectedProgressPercentText
                        color: Theme.textPrimary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeSmall
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 8
                    radius: 4
                    color: Theme.bgInput
                    clip: true

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        width: parent.width * taskExecutionBridge.selectedProgressPercent / 100
                        radius: 4
                        color: Theme.accentBlueLight
                    }
                }

                Button {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 28
                    text: "全选任务"
                    onClicked: taskExecutionBridge.selectAllTasks(true)
                    background: Rectangle {
                        color: parent.hovered ? Theme.bgButtonHover : Theme.bgButton
                        border.color: Theme.borderColor
                        radius: 3
                    }
                    contentItem: Text {
                        text: parent.text
                        color: Theme.textPrimary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeNormal
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }
    }

    component SelectorRow: RowLayout {
        property string label: ""
        property string value: ""

        Layout.fillWidth: true

        Text {
            text: parent.label
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            Layout.preferredWidth: 60
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 25
            color: Theme.bgInput
            border.color: Theme.borderColor
            border.width: 1

            Text {
                anchors.fill: parent
                anchors.leftMargin: 8
                anchors.rightMargin: 8
                text: parent.parent.value
                color: Theme.textPrimary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeNormal
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
        }
    }

    component ToolGlyph: Text {
        color: Theme.textSecondary
        font.family: Theme.fontFamily
        font.pixelSize: 15
        verticalAlignment: Text.AlignVCenter
    }
}
