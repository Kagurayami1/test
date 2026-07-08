import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    property string workpieceName: workpieceBridge.selectedName
    property string workpiecePath: workpieceBridge.selectedPath
    property string workpieceFormat: workpieceBridge.selectedFormat
    property string modifiedTime: workpieceBridge.selectedModifiedTime
    property string weldSidecarName: workpieceBridge.selectedWeldSidecarName
    property int weldCount: workpieceBridge.selectedWeldCount
    property string previewSource: workpieceBridge.selectedThumbnailSource

    signal closed()
    signal largePreviewRequested()

    function openRenameDialog() {
        renameDialog.open()
    }

    function openDeleteDialog() {
        deleteDialog.open()
    }

    color: Theme.bgPanel
    border.color: Theme.borderColor
    border.width: 1

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 15
        spacing: 15

        RowLayout {
            Layout.fillWidth: true

            Text {
                Layout.fillWidth: true
                text: root.workpieceName || "未选择工件"
                color: "white"
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeLarge
                font.bold: true
                elide: Text.ElideRight
            }

            Rectangle {
                Layout.preferredWidth: 28
                Layout.preferredHeight: 28
                color: closeMouse.containsMouse ? Theme.bgButtonHover : "transparent"
                radius: 3

                Text {
                    anchors.centerIn: parent
                    text: "×"
                    color: Theme.textSecondary
                    font.family: Theme.fontFamily
                    font.pixelSize: 18
                }

                MouseArea {
                    id: closeMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.closed()
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "#1a1a1a"
            radius: 4
            border.color: Theme.borderColor
            border.width: 1
            clip: true

            gradient: Gradient {
                GradientStop { position: 0.0; color: "#333333" }
                GradientStop { position: 1.0; color: "#1a1a1a" }
            }

            Canvas {
                anchors.centerIn: parent
                width: Math.min(parent.width * 0.75, 190)
                height: width
                opacity: 0.7
                visible: root.previewSource.length === 0

                onPaint: {
                    var ctx = getContext("2d")
                    ctx.clearRect(0, 0, width, height)
                    ctx.strokeStyle = "#666666"
                    ctx.fillStyle = "rgba(255,255,255,0.06)"
                    ctx.lineWidth = 3
                    var pad = width * 0.18
                    ctx.beginPath()
                    ctx.moveTo(width / 2, pad)
                    ctx.lineTo(width - pad, width * 0.34)
                    ctx.lineTo(width - pad, width * 0.7)
                    ctx.lineTo(width / 2, width - pad)
                    ctx.lineTo(pad, width * 0.7)
                    ctx.lineTo(pad, width * 0.34)
                    ctx.closePath()
                    ctx.fill()
                    ctx.stroke()
                    ctx.beginPath()
                    ctx.moveTo(width / 2, pad)
                    ctx.lineTo(width / 2, width - pad)
                    ctx.moveTo(pad, width * 0.34)
                    ctx.lineTo(width - pad, width * 0.7)
                    ctx.moveTo(width - pad, width * 0.34)
                    ctx.lineTo(pad, width * 0.7)
                    ctx.stroke()
                }

                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
            }

            Image {
                anchors.fill: parent
                anchors.margins: 12
                visible: root.previewSource.length > 0
                source: root.previewSource
                fillMode: Image.PreserveAspectFit
                smooth: true
                asynchronous: true
                cache: false
            }

            Text {
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.margins: 10
                text: "↕"
                color: "#888888"
                font.pixelSize: 24
            }
        }

        Rectangle {
            Layout.fillWidth: true
            color: Theme.bgToolbar
            border.color: Theme.borderColor
            border.width: 1
            radius: 4
            implicitHeight: detailColumn.implicitHeight + 20

            ColumnLayout {
                id: detailColumn
                anchors.fill: parent
                anchors.margins: 10
                spacing: 7

                DetailLine { label: "工件名称:"; value: root.workpieceName }
                DetailLine { label: "文件位置:"; value: root.workpiecePath; wrap: true }
                DetailLine { label: "格式:"; value: root.workpieceFormat }
                DetailLine { label: "修改时间:"; value: root.modifiedTime }
                DetailLine {
                    label: "焊缝文件:"
                    value: root.weldSidecarName + " / " + root.weldCount + " 条"
                    valueColor: root.weldCount > 0 ? Theme.statusGreen : Theme.textSecondary
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            PanelButton {
                Layout.fillWidth: true
                text: "重命名"
                onClicked: renameDialog.open()
            }

            PanelButton {
                Layout.fillWidth: true
                text: "删除"
                danger: true
                onClicked: deleteDialog.open()
            }
        }

        PanelButton {
            Layout.fillWidth: true
            Layout.preferredHeight: 40
            text: "大窗口预览"
            primary: true
            onClicked: root.largePreviewRequested()
        }
    }

    Dialog {
        id: renameDialog
        title: "重命名工件"
        modal: true
        standardButtons: Dialog.Ok | Dialog.Cancel
        x: Math.round((root.width - width) / 2)
        y: 80
        width: 320

        TextField {
            id: renameField
            width: parent.width
            text: workpieceBridge.selectedName
            selectByMouse: true
        }

        onAccepted: workpieceBridge.renameSelected(renameField.text)
        onOpened: {
            renameField.text = workpieceBridge.selectedName
            renameField.selectAll()
            renameField.forceActiveFocus()
        }
    }

    Dialog {
        id: deleteDialog
        title: "删除工件"
        modal: true
        standardButtons: Dialog.Yes | Dialog.No
        x: Math.round((root.width - width) / 2)
        y: 80
        width: 340

        Text {
            width: parent.width
            text: "确定删除“" + workpieceBridge.selectedName + "”？关联焊缝 JSON 也会一并删除。"
            wrapMode: Text.WordWrap
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        onAccepted: workpieceBridge.deleteSelected()
    }

    component DetailLine: RowLayout {
        property string label: ""
        property string value: ""
        property bool wrap: false
        property color valueColor: Theme.textSecondary

        Layout.fillWidth: true
        spacing: 6

        Text {
            text: label
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            font.bold: true
        }

        Text {
            Layout.fillWidth: true
            text: value
            color: valueColor
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            wrapMode: wrap ? Text.WrapAnywhere : Text.NoWrap
            elide: wrap ? Text.ElideNone : Text.ElideRight
        }
    }

    component PanelButton: Rectangle {
        property string text: ""
        property bool primary: false
        property bool danger: false
        signal clicked()

        Layout.preferredHeight: 32
        color: buttonMouse.containsMouse ? (primary ? Theme.accentBlueHover : Theme.bgButtonHover) : (primary ? Theme.accentBlue : "transparent")
        border.color: danger ? Theme.statusRed : (primary ? Theme.accentBlueHover : Theme.accentBlueLight)
        border.width: 1
        radius: 3

        Text {
            anchors.centerIn: parent
            text: parent.text
            color: parent.danger ? Theme.statusRed : (parent.primary ? "white" : Theme.accentBlueLight)
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        MouseArea {
            id: buttonMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }
}
