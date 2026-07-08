import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    property string title: ""
    property bool expanded: true
    default property alias content: contentColumn.data

    color: "transparent"
    width: parent ? parent.width : 320
    implicitHeight: 20 + header.height + (expanded ? contentColumn.implicitHeight + 10 : 0)

    Column {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 0

        Rectangle {
            id: header
            width: parent.width
            height: 28
            color: Theme.bgToolbar
            border.color: Theme.borderColor
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10

                Text {
                    text: root.title
                    color: Theme.textPrimary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                    font.bold: true
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }

                Text {
                    text: root.expanded ? "^" : "v"
                    color: Theme.textPrimary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                    horizontalAlignment: Text.AlignRight
                }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.expanded = !root.expanded
            }
        }

        Item {
            width: parent.width
            height: root.expanded ? contentColumn.implicitHeight + 10 : 0
            clip: true

            Column {
                id: contentColumn
                width: parent.width
                y: 10
                spacing: 8
            }
        }
    }
}
