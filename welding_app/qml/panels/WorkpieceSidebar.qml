import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    signal workpiecePicked(int row)

    color: Theme.bgPanel
    border.color: Theme.borderColor
    border.width: 1

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 10

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 38
            radius: 3
            color: Theme.accentBlue
            border.color: Theme.accentBlueHover
            border.width: 1

            Text {
                anchors.centerIn: parent
                text: "工件列表"
                color: "white"
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeLarge
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Text {
                Layout.fillWidth: true
                text: "分类"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeNormal
            }

            Text {
                text: "+"
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: 18
            }
        }

        ListView {
            id: categoryList
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(220, contentHeight)
            clip: true
            model: workpieceCategoryModel

            delegate: Rectangle {
                width: categoryList.width
                height: 34
                color: model.selected ? Theme.accentBlue : (catMouse.containsMouse ? Theme.bgButton : "transparent")

                Rectangle {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: model.selected ? 2 : 0
                    height: 20
                    color: Theme.accentBlueLight
                }

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10 + Math.max(0, model.level) * 18
                    anchors.rightMargin: 10

                    Text {
                        Layout.fillWidth: true
                        text: (model.level === 1 ? "└ " : "") + model.name
                        color: model.selected ? "white" : Theme.textPrimary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeNormal
                        elide: Text.ElideRight
                    }

                    Text {
                        text: model.count
                        color: model.selected ? "white" : Theme.textSecondary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeSmall
                    }
                }

                MouseArea {
                    id: catMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: workpieceBridge.setCategoryFilter(model.name, model.parent, model.level)
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: "工件列表"
            color: Theme.textSecondary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        ListView {
            id: fileList
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: workpieceModel
            boundsBehavior: Flickable.StopAtBounds

            delegate: Rectangle {
                width: fileList.width
                height: 34
                radius: 4
                color: model.selected ? Theme.accentBlue : (fileMouse.containsMouse ? Theme.bgButton : "transparent")

                Text {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 10
                    text: model.name
                    color: model.selected ? "white" : Theme.textPrimary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }

                MouseArea {
                    id: fileMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        workpieceBridge.selectWorkpiece(index)
                        root.workpiecePicked(index)
                    }
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: "共 " + workpieceBridge.visibleCount + " / " + workpieceBridge.totalCount + " 个工件"
            color: Theme.textSecondary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            elide: Text.ElideRight
        }
    }
}
