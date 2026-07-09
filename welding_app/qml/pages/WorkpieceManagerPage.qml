import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0
import "../components"
import "../panels"

Rectangle {
    id: root
    objectName: "workpieceManagerPage"

    property bool largePreview: false
    property bool detailPanelOpen: true
    readonly property bool detailVisible: root.detailPanelOpen
                                           && workpieceBridge.selectedPath !== ""

    function openDetailForCurrentSelection() {
        root.detailPanelOpen = true
    }

    function closeDetailForCurrentSelection() {
        root.detailPanelOpen = false
    }

    function activateWorkpiece(row, openLargePreview) {
        workpieceBridge.selectWorkpiece(row)
        workpieceBridge.requestThumbnail(row)
        if (openLargePreview)
            root.largePreview = true
    }

    color: Theme.bgMain

    Loader {
        anchors.fill: parent
        sourceComponent: root.largePreview ? largePreviewView : defaultView
    }

    Component {
        id: defaultView

        RowLayout {
            id: defaultRoot

            anchors.fill: parent
            spacing: 0

            property string detailPath: ""
            property string detailName: ""
            property string detailFormat: ""
            property string detailModifiedTime: ""
            property string detailWeldSidecarName: ""
            property string detailThumbnailSource: ""
            property int detailWeldCount: 0

            Component.onCompleted: syncDetail()

            function syncDetail() {
                var nextPath = workpieceBridge.selectedPath
                detailPath = nextPath
                detailName = workpieceBridge.selectedName
                detailFormat = workpieceBridge.selectedFormat
                detailModifiedTime = workpieceBridge.selectedModifiedTime
                detailWeldSidecarName = workpieceBridge.selectedWeldSidecarName
                detailWeldCount = workpieceBridge.selectedWeldCount
                detailThumbnailSource = workpieceBridge.selectedThumbnailSource
            }

            function revealWorkpiece(row) {
                Qt.callLater(function() {
                    var target = row >= 0 ? row : workpieceBridge.selectedVisibleIndex
                    if (target < 0 || target >= grid.count) {
                        return
                    }
                    grid.forceLayout()
                    grid.currentIndex = target
                    grid.positionViewAtIndex(target, GridView.Center)

                    var columns = Math.max(1, Math.floor(grid.width / grid.cellWidth))
                    var targetRow = Math.floor(target / columns)
                    var centeredY = targetRow * grid.cellHeight - Math.max(0, (grid.height - grid.cellHeight) / 2)
                    var maxY = Math.max(0, grid.contentHeight - grid.height)
                    grid.contentY = Math.max(0, Math.min(centeredY, maxY))
                })
            }

            Connections {
                target: workpieceBridge

                function onSelectionChanged() {
                    root.detailPanelOpen = workpieceBridge.selectedPath !== ""
                    defaultRoot.syncDetail()
                    defaultRoot.revealWorkpiece(workpieceBridge.selectedVisibleIndex)
                }

                function onSelectedThumbnailChanged() {
                    defaultRoot.syncDetail()
                }
            }

            WorkpieceSidebar {
                Layout.preferredWidth: 250
                Layout.fillHeight: true
                onWorkpiecePicked: function(row) {
                    root.activateWorkpiece(row, false)
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: Theme.bgMain

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 20
                    spacing: 20

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 12

                        Text {
                            Layout.fillWidth: true
                            text: workpieceBridge.currentCategoryTitle
                            color: "white"
                            font.family: Theme.fontFamily
                            font.pixelSize: 22
                            font.bold: true
                            elide: Text.ElideRight
                        }

                        ToolbarButton { text: "+ 新增"; onClicked: workpieceBridge.importWorkpieceFromDialog() }
                        ToolbarButton {
                            text: "重命名"
                            enabled: workpieceBridge.selectedName !== ""
                            onClicked: {
                                root.openDetailForCurrentSelection()
                                detailPanel.openRenameDialog()
                            }
                        }
                        ToolbarButton {
                            text: "删除"
                            enabled: workpieceBridge.selectedName !== ""
                            onClicked: {
                                root.openDetailForCurrentSelection()
                                detailPanel.openDeleteDialog()
                            }
                        }
                        ToolbarButton { text: "刷新"; onClicked: workpieceBridge.refreshCatalog() }
                    }

                    TextField {
                        id: searchField
                        Layout.fillWidth: true
                        Layout.preferredHeight: 38
                        placeholderText: "搜索工件名称，文件名..."
                        selectByMouse: true
                        color: "white"
                        placeholderTextColor: Theme.textMuted
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeNormal
                        background: Rectangle {
                            color: Theme.bgPanel
                            border.color: Theme.borderColor
                            border.width: 1
                            radius: 4
                        }
                        onTextChanged: workpieceBridge.setSearchQuery(text)
                    }

                    GridView {
                        id: grid
                        objectName: "workpieceGrid"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: workpieceModel
                        cellWidth: Math.max(280, Math.floor(width / Math.max(1, Math.floor(width / 300))))
                        cellHeight: 256
                        boundsBehavior: Flickable.StopAtBounds

                        function activateWorkpiece(row, openLargePreview) {
                            root.activateWorkpiece(row, openLargePreview)
                        }

                        delegate: Item {
                            id: cardDelegate

                            width: grid.cellWidth
                            height: grid.cellHeight

                            function activate(openLargePreview) {
                                cardDelegate.GridView.view.activateWorkpiece(index, openLargePreview)
                            }

                            WorkpieceCard {
                                anchors.fill: parent
                                anchors.margins: 10
                                name: model.name
                                meta: model.meta
                                kind: model.kind
                                modifiedLabel: model.modifiedLabel
                                selected: model.selected
                                hasWeldSidecar: model.hasWeldSidecar
                                weldCount: model.weldCount
                                thumbnailSource: model.thumbnailSource
                                thumbnailState: model.thumbnailState
                                Component.onCompleted: workpieceBridge.requestThumbnail(index)
                                onClicked: cardDelegate.activate(false)
                                onDoubleClicked: cardDelegate.activate(true)
                            }
                        }

                        Text {
                            anchors.centerIn: parent
                            visible: grid.count === 0
                            text: "暂无工件\n请点击“新增”导入工件模型或刷新目录"
                            color: Theme.textSecondary
                            horizontalAlignment: Text.AlignHCenter
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontSizeLarge
                        }
                    }
                }
            }

            WorkpieceDetailPanel {
                id: detailPanel
                objectName: "workpieceDetailPanel"
                readonly property bool panelOpen: root.detailVisible && workpieceBridge.selectedName !== ""

                Layout.preferredWidth: panelOpen ? 320 : 0
                Layout.maximumWidth: panelOpen ? 320 : 0
                Layout.minimumWidth: 0
                Layout.fillHeight: true
                visible: panelOpen
                workpieceName: defaultRoot.detailName
                workpiecePath: defaultRoot.detailPath
                workpieceFormat: defaultRoot.detailFormat
                modifiedTime: defaultRoot.detailModifiedTime
                weldSidecarName: defaultRoot.detailWeldSidecarName
                weldCount: defaultRoot.detailWeldCount
                previewSource: defaultRoot.detailThumbnailSource
                onClosed: {
                    root.closeDetailForCurrentSelection()
                }
                onLargePreviewRequested: {
                    workpieceBridge.requestSelectedThumbnail()
                    root.largePreview = true
                }
            }
        }
    }

    Component {
        id: largePreviewView

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 40
                color: Theme.bgMain
                border.color: Theme.borderColor
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 15
                    anchors.rightMargin: 15
                    spacing: 10

                    Text {
                        text: workpieceBridge.selectedName
                        color: "white"
                        font.family: Theme.fontFamily
                        font.pixelSize: 16
                        font.bold: true
                        elide: Text.ElideRight
                    }

                    Text {
                        Layout.fillWidth: true
                        text: workpieceBridge.selectedFormat + " - " + workpieceBridge.selectedModifiedTime
                        color: Theme.textSecondary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeNormal
                        elide: Text.ElideRight
                    }

                    ToolbarButton {
                        text: "× 关闭"
                        onClicked: root.largePreview = false
                    }
                }
            }

            WorkpieceWeldToolbar {
                Layout.fillWidth: true
                Layout.preferredHeight: 70
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: "#111111"
                clip: true

                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#2a2a2a" }
                    GradientStop { position: 1.0; color: "#111111" }
                }

                Canvas {
                    id: previewGrid
                    anchors.fill: parent
                    opacity: 0.65

                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.clearRect(0, 0, width, height)
                        ctx.strokeStyle = "rgba(255,255,255,0.04)"
                        ctx.lineWidth = 1
                        var step = 46
                        for (var x = 0; x < width; x += step) {
                            ctx.beginPath()
                            ctx.moveTo(x, 0)
                            ctx.lineTo(x, height)
                            ctx.stroke()
                        }
                        for (var y = 0; y < height; y += step) {
                            ctx.beginPath()
                            ctx.moveTo(0, y)
                            ctx.lineTo(width, y)
                            ctx.stroke()
                        }
                    }

                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                }

                Canvas {
                    anchors.centerIn: parent
                    width: Math.min(parent.width * 0.42, 360)
                    height: width
                    opacity: 0.55
                    visible: workpieceBridge.selectedThumbnailSource.length === 0

                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.clearRect(0, 0, width, height)
                        ctx.strokeStyle = "rgba(255,255,255,0.18)"
                        ctx.fillStyle = "rgba(255,255,255,0.05)"
                        ctx.lineWidth = 4
                        var pad = width * 0.16
                        ctx.beginPath()
                        ctx.moveTo(width / 2, pad)
                        ctx.lineTo(width - pad, width * 0.35)
                        ctx.lineTo(width - pad, width * 0.72)
                        ctx.lineTo(width / 2, width - pad)
                        ctx.lineTo(pad, width * 0.72)
                        ctx.lineTo(pad, width * 0.35)
                        ctx.closePath()
                        ctx.fill()
                        ctx.stroke()
                        ctx.beginPath()
                        ctx.moveTo(width / 2, pad)
                        ctx.lineTo(width / 2, width - pad)
                        ctx.moveTo(pad, width * 0.35)
                        ctx.lineTo(width - pad, width * 0.72)
                        ctx.moveTo(width - pad, width * 0.35)
                        ctx.lineTo(pad, width * 0.72)
                        ctx.stroke()
                    }

                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                }

                Image {
                    anchors.fill: parent
                    anchors.margins: 30
                    visible: workpieceBridge.selectedThumbnailSource.length > 0
                    source: workpieceBridge.selectedThumbnailSource
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    asynchronous: true
                }

                Text {
                    anchors.left: parent.left
                    anchors.bottom: parent.bottom
                    anchors.margins: 20
                    text: "↕"
                    color: "#555555"
                    font.pixelSize: 24
                }
            }
        }
    }

    component ToolbarButton: Rectangle {
        property string text: ""
        property bool enabled: true
        signal clicked()

        Layout.preferredWidth: Math.max(72, buttonText.implicitWidth + 22)
        Layout.preferredHeight: 32
        color: !enabled ? "#202020" : (buttonMouse.containsMouse ? Theme.bgButtonHover : "transparent")
        border.color: enabled ? Theme.accentBlueLight : Theme.borderColor
        border.width: 1
        radius: 3
        opacity: enabled ? 1.0 : 0.45

        Text {
            id: buttonText
            anchors.centerIn: parent
            text: parent.text
            color: Theme.accentBlueLight
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        MouseArea {
            id: buttonMouse
            anchors.fill: parent
            enabled: parent.enabled
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }
}
