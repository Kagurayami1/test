import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    property string name: ""
    property string meta: ""
    property string kind: "STL"
    property string modifiedLabel: ""
    property bool selected: false
    property bool hasWeldSidecar: false
    property int weldCount: 0
    property string thumbnailSource: ""
    property string thumbnailState: "idle"

    signal clicked()
    signal doubleClicked()

    height: 236
    color: Theme.bgToolbar
    border.color: selected ? Theme.accentBlueLight : (mouseArea.containsMouse ? Theme.borderLight : Theme.borderColor)
    border.width: selected ? 2 : 1
    radius: 6
    clip: true

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 140
            color: "#1e1e1e"
            border.color: Theme.borderColor
            border.width: 1

            Image {
                anchors.fill: parent
                anchors.margins: 8
                visible: root.thumbnailSource.length > 0
                source: root.thumbnailSource
                fillMode: Image.PreserveAspectFit
                smooth: true
                asynchronous: true
            }

            Canvas {
                anchors.fill: parent
                visible: root.thumbnailSource.length === 0 && root.kind !== "PCD"
                opacity: 0.9

                onPaint: {
                    var ctx = getContext("2d")
                    ctx.clearRect(0, 0, width, height)
                    ctx.strokeStyle = "#555555"
                    ctx.fillStyle = "#2b2b2b"
                    ctx.lineWidth = 2
                    var cx = width / 2
                    var cy = height / 2
                    var s = Math.min(width, height) * 0.34
                    ctx.beginPath()
                    ctx.moveTo(cx, cy - s)
                    ctx.lineTo(cx + s * 0.86, cy - s * 0.5)
                    ctx.lineTo(cx + s * 0.86, cy + s * 0.5)
                    ctx.lineTo(cx, cy + s)
                    ctx.lineTo(cx - s * 0.86, cy + s * 0.5)
                    ctx.lineTo(cx - s * 0.86, cy - s * 0.5)
                    ctx.closePath()
                    ctx.fill()
                    ctx.stroke()
                    ctx.beginPath()
                    ctx.moveTo(cx, cy - s)
                    ctx.lineTo(cx, cy + s)
                    ctx.moveTo(cx - s * 0.86, cy - s * 0.5)
                    ctx.lineTo(cx + s * 0.86, cy + s * 0.5)
                    ctx.moveTo(cx + s * 0.86, cy - s * 0.5)
                    ctx.lineTo(cx - s * 0.86, cy + s * 0.5)
                    ctx.stroke()
                }

                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
            }

            Text {
                anchors.centerIn: parent
                text: {
                    if (root.thumbnailSource.length > 0) {
                        return ""
                    }
                    if (root.kind === "PCD") {
                        return "PCD"
                    }
                    if (root.thumbnailState === "loading") {
                        return "Loading"
                    }
                    return ""
                }
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: 24
                font.bold: true
            }

            Rectangle {
                anchors.top: parent.top
                anchors.right: parent.right
                anchors.margins: 8
                width: weldBadgeText.implicitWidth + 14
                height: 22
                radius: 3
                visible: root.hasWeldSidecar
                color: "#253b2a"
                border.color: Theme.statusGreen
                border.width: 1

                Text {
                    id: weldBadgeText
                    anchors.centerIn: parent
                    text: root.weldCount + " 条焊缝"
                    color: Theme.statusGreen
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeSmall
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 12
            spacing: 8

            Text {
                Layout.fillWidth: true
                text: root.name
                color: "white"
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeLarge
                font.bold: true
                elide: Text.ElideRight
            }

            Text {
                Layout.fillWidth: true
                text: root.meta
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeSmall
                elide: Text.ElideRight
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true

                Text {
                    Layout.fillWidth: true
                    text: root.modifiedLabel
                    color: Theme.textSecondary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeSmall
                    elide: Text.ElideRight
                }

                Text {
                    text: "● 可用"
                    color: Theme.statusGreen
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeSmall
                }
            }
        }
    }

    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
        onDoubleClicked: root.doubleClicked()
    }
}
