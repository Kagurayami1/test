import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0
import "../components"
import "../panels"

Item {
    id: root

    RowLayout {
        anchors.fill: parent
        spacing: 0

        WeldTaskSidebar {
            Layout.preferredWidth: Theme.sidebarWidth
            Layout.fillHeight: true
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            Rectangle {
                id: viewport
                objectName: "simulationViewportHost"
                property bool realSimulationActive: typeof simulationBridge !== "undefined"
                                                    && simulationBridge.viewportAttached
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: realSimulationActive ? "transparent" : "#111111"
                clip: true

                gradient: Gradient {
                    GradientStop { position: 0.0; color: viewport.realSimulationActive ? "transparent" : "#2a2a2a" }
                    GradientStop { position: 1.0; color: viewport.realSimulationActive ? "transparent" : "#111111" }
                }

                Canvas {
                    id: floorGrid
                    anchors.fill: parent
                    visible: !viewport.realSimulationActive
                    opacity: 0.75

                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.clearRect(0, 0, width, height)
                        ctx.strokeStyle = "rgba(255, 255, 255, 0.055)"
                        ctx.lineWidth = 1
                        var horizon = height * 0.52
                        var bottom = height * 1.18
                        var center = width * 0.5

                        for (var i = 0; i < 18; i++) {
                            var t = i / 17
                            var y = horizon + Math.pow(t, 1.8) * (bottom - horizon)
                            ctx.beginPath()
                            ctx.moveTo(-width * 0.25, y)
                            ctx.lineTo(width * 1.25, y)
                            ctx.stroke()
                        }

                        for (var j = -12; j <= 12; j++) {
                            var xBottom = center + j * 58
                            var xTop = center + j * 8
                            ctx.beginPath()
                            ctx.moveTo(xTop, horizon)
                            ctx.lineTo(xBottom, bottom)
                            ctx.stroke()
                        }
                    }

                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                }

                ColumnLayout {
                    anchors.centerIn: parent
                    visible: !viewport.realSimulationActive
                    spacing: 10

                    ToolButton {
                        Layout.alignment: Qt.AlignHCenter
                        icon.source: "file:///d:/QHY/visiable-weld-robot/resources/icons/robot.svg"
                        icon.color: Theme.borderLight
                        icon.width: 48
                        icon.height: 48
                        background: Item {}
                        enabled: false
                    }

                    Text {
                        text: typeof simulationBridge !== "undefined" ? simulationBridge.statusText : "3D Simulation View"
                        color: Theme.borderLight
                        font.family: Theme.fontFamily
                        font.pixelSize: 24
                    }
                }

                SystemStatusOverlay {
                    objectName: "hybridOverlay.systemStatus"
                    property bool hybridViewportOverlay: true
                    z: 200

                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.topMargin: 15
                    anchors.leftMargin: 15
                }

                PlaybackOverlay {
                    objectName: "hybridOverlay.playback"
                    property bool hybridViewportOverlay: true

                    anchors.top: parent.top
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.topMargin: 15
                }

                ViewCube {
                    objectName: "hybridOverlay.viewCube"
                    property bool hybridViewportOverlay: true
                    z: 200
                    azimuth: typeof simulationBridge !== "undefined"
                             ? simulationBridge.cameraAzimuth : 135
                    elevation: typeof simulationBridge !== "undefined"
                               ? simulationBridge.cameraElevation : -22

                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.topMargin: 15
                    anchors.rightMargin: 15
                }

                TcpTelemetryOverlay {
                    objectName: "hybridOverlay.tcpTelemetry"
                    property bool hybridViewportOverlay: true

                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.rightMargin: 15
                    anchors.bottomMargin: 15
                }
            }

            BottomMonitorPanel {
                Layout.fillWidth: true
                Layout.preferredHeight: 200
            }
        }

        RightControlSidebar {
            Layout.preferredWidth: Theme.sidebarWidth
            Layout.fillHeight: true
        }
    }

    component PlaybackOverlay: Rectangle {
        id: playbackOverlayRoot

        property bool running: true

        width: 330
        height: 94
        color: "#b31e1e1e"
        border.color: Theme.borderColor
        border.width: 1
        radius: 4

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 8

            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 15

                PlaybackButton {
                    text: "|<"
                    onClicked: {
                        taskExecutionBridge.requestAction("resetSimulation")
                        if (typeof simulationBridge !== "undefined")
                            simulationBridge.resetSimulation()
                    }
                }
                PlaybackButton { text: "<<"; onClicked: taskExecutionBridge.requestAction("stepBackward") }
                PlaybackButton {
                    text: playbackOverlayRoot.running ? "II" : ">"
                    active: true
                    activeColor: playbackOverlayRoot.running ? Theme.statusYellow : Theme.accentBlueLight
                    onClicked: {
                        if (playbackOverlayRoot.running) {
                            taskExecutionBridge.requestAction("pauseTask")
                            if (typeof simulationBridge !== "undefined")
                                simulationBridge.setPaused(true)
                            playbackOverlayRoot.running = false
                        } else {
                            taskExecutionBridge.requestAction("simulate")
                            if (typeof simulationBridge !== "undefined") {
                                simulationBridge.setPaused(false)
                                simulationBridge.runPreview()
                            }
                            playbackOverlayRoot.running = true
                        }
                    }
                }
                PlaybackButton { text: ">>"; onClicked: taskExecutionBridge.requestAction("stepForward") }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 15

                SpeedRow { label: "仿真速度"; value: 9 }
                SpeedRow { label: "步进速度"; value: 10 }
            }
        }
    }

    component PlaybackButton: Rectangle {
        property string text: ""
        property bool active: false
        property color activeColor: Theme.accentBlueLight
        signal clicked()

        Layout.preferredWidth: 30
        Layout.preferredHeight: 30
        radius: 15
        color: mouseArea.containsMouse ? Theme.accentBlue : Theme.bgButton

        Text {
            anchors.centerIn: parent
            text: parent.text
            color: parent.active ? parent.activeColor : Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            font.bold: true
        }

        MouseArea {
            id: mouseArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }

    component SpeedRow: RowLayout {
        id: speedRowRoot

        property string label: ""
        property int value: 0
        property real currentValue: value

        Layout.fillWidth: true
        spacing: 5

        Text {
            text: parent.label
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeSmall
        }

        Slider {
            from: 1
            to: 10
            value: speedRowRoot.currentValue
            Layout.preferredWidth: 80
            onMoved: speedRowRoot.currentValue = value
            onValueChanged: speedRowRoot.currentValue = value
        }

        Text {
            text: String(Math.round(speedRowRoot.currentValue))
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeSmall
        }
    }
}
