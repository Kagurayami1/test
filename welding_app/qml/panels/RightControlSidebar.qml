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

    Flickable {
        anchors.fill: parent
        contentWidth: width
        contentHeight: contentColumn.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        clip: true

        Column {
            id: contentColumn
            width: root.width
            spacing: 0

            AccordionSection {
                title: "相机控制"

                PanelButton {
                    text: "拍照保存"
                    primary: true
                    width: parent.width
                    onClicked: taskExecutionBridge.requestAction("capturePointCloud")
                }

                PanelButton {
                    text: "查看采集结果"
                    width: parent.width
                    onClicked: taskExecutionBridge.requestAction("openCaptureResult")
                }

                CheckBoxLine { text: "叠加到仿真画面"; checked: true }

                PanelButton {
                    text: "清除叠加结果"
                    width: parent.width
                    onClicked: taskExecutionBridge.requestAction("clearSimulationOverlay")
                }
            }

            AccordionSection {
                title: "仿真模型"

                RowLayout {
                    width: parent.width
                    spacing: 5

                    ComboBox {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 30
                        model: simulationModel
                        textRole: "name"
                        valueRole: "key"
                        onActivated: taskExecutionBridge.selectSimulationModel(currentValue)
                    }

                    PanelButton {
                        text: "加载"
                        Layout.preferredWidth: 54
                        onClicked: {
                            taskExecutionBridge.loadSimulationModelAction()
                            if (typeof simulationBridge !== "undefined")
                                simulationBridge.loadModel(taskExecutionBridge.selectedModelKey)
                        }
                    }

                    PanelButton {
                        text: "复位"
                        Layout.preferredWidth: 54
                        onClicked: {
                            taskExecutionBridge.requestAction("resetSimulation")
                            if (typeof simulationBridge !== "undefined")
                                simulationBridge.resetSimulation()
                        }
                    }
                }

                CheckBoxLine {
                    text: "实机关节同步到仿真"
                    checked: typeof simulationBridge !== "undefined" && simulationBridge.jointMirrorEnabled
                    onToggled: {
                        if (typeof simulationBridge !== "undefined")
                            simulationBridge.setJointMirrorEnabled(checked)
                    }
                }
                CheckBoxLine {
                    text: "实机 TCP 同步到仿真"
                    checked: typeof simulationBridge !== "undefined" && simulationBridge.tcpMirrorEnabled
                    onToggled: {
                        if (typeof simulationBridge !== "undefined")
                            simulationBridge.setTcpMirrorEnabled(checked)
                    }
                }
            }

            AccordionSection {
                title: "仿真关节测试"

                GridLayout {
                    width: parent.width
                    columns: 2
                    rowSpacing: 6
                    columnSpacing: 8

                    JointInput { label: "J1°"; jointIndex: 0; value: "0.000" }
                    JointInput { label: "J2°"; jointIndex: 1; value: "0.000" }
                    JointInput { label: "J3°"; jointIndex: 2; value: "0.000" }
                    JointInput { label: "J4°"; jointIndex: 3; value: "0.000" }
                    JointInput { label: "J5°"; jointIndex: 4; value: "0.000" }
                    JointInput { label: "J6°"; jointIndex: 5; value: "0.000" }
                }

                PanelButton {
                    text: "关节运动到该点 (仿真)"
                    primary: true
                    width: parent.width
                    onClicked: {
                        taskExecutionBridge.requestAction("simulateJointMove")
                        if (typeof simulationBridge !== "undefined")
                            simulationBridge.applyJointTest()
                    }
                }
            }

            AccordionSection {
                title: "执行控制"

                GridLayout {
                    width: parent.width
                    columns: 2
                    rowSpacing: 8
                    columnSpacing: 8

                    PanelButton {
                        text: "开始任务"
                        primary: true
                        Layout.columnSpan: 2
                        Layout.fillWidth: true
                        onClicked: taskExecutionBridge.requestAction("startTask")
                    }

                    PanelButton {
                        text: "暂停"
                        warning: true
                        Layout.fillWidth: true
                        onClicked: {
                            taskExecutionBridge.requestAction("pauseTask")
                            if (typeof simulationBridge !== "undefined")
                                simulationBridge.setPaused(true)
                        }
                    }

                    PanelButton {
                        text: "继续"
                        success: true
                        Layout.fillWidth: true
                        onClicked: {
                            taskExecutionBridge.requestAction("resumeTask")
                            if (typeof simulationBridge !== "undefined")
                                simulationBridge.setPaused(false)
                        }
                    }

                    PanelButton {
                        text: "停止"
                        danger: true
                        Layout.fillWidth: true
                        onClicked: {
                            taskExecutionBridge.requestAction("stopTask")
                            if (typeof simulationBridge !== "undefined")
                                simulationBridge.setPaused(true)
                        }
                    }

                    PanelButton {
                        text: "仿真运行"
                        Layout.fillWidth: true
                        onClicked: {
                            taskExecutionBridge.requestAction("simulate")
                            if (typeof simulationBridge !== "undefined") {
                                simulationBridge.setPaused(false)
                                simulationBridge.runPreview()
                            }
                        }
                    }
                }
            }

            AccordionSection {
                title: "焊接参数"

                ParamInput { label: "焊接电流"; value: "220"; unit: "A" }
                ParamInput { label: "焊接电压"; value: "24.0"; unit: "V" }
                ParamInput { label: "焊接速度"; value: "8.0"; unit: "mm/s" }
                ParamInput { label: "摆焊幅度"; value: "2.0"; unit: "mm" }
            }

            AccordionSection {
                title: "轴点动"

                RowLayout {
                    width: parent.width
                    spacing: 10
                    CheckBoxLine { text: "关节"; checked: true }
                    CheckBoxLine { text: "世界" }
                    CheckBoxLine { text: "工具" }
                    CheckBoxLine { text: "基座" }
                }

                GridLayout {
                    width: parent.width
                    columns: 2
                    rowSpacing: 10
                    columnSpacing: 10

                    JogAxis { axis: "W.X" }
                    JogAxis { axis: "W.Y" }
                    JogAxis { axis: "W.Z" }
                    JogAxis { axis: "W.A" }
                    JogAxis { axis: "W.B" }
                    JogAxis { axis: "W.C" }
                    JogAxis { axis: "G.X" }
                    JogAxis { axis: "G.Y" }
                }

                SettingSlider { label: "步进"; value: 50 }
                SettingSlider { label: "快速"; value: 80 }
            }

            AccordionSection {
                title: "轴监控"

                AxisMonitorRow { axis: "轴"; coord: "坐标"; speed: "速度"; header: true }
                AxisMonitorRow { axis: "J1"; coord: "0.000°"; speed: "0.000" }
                AxisMonitorRow { axis: "J2"; coord: "0.000°"; speed: "0.000" }
                AxisMonitorRow { axis: "J3"; coord: "0.000°"; speed: "0.000" }
            }
        }
    }

    component PanelButton: Rectangle {
        id: buttonRoot

        property string text: ""
        property bool primary: false
        property bool success: false
        property bool warning: false
        property bool danger: false
        signal clicked()

        implicitHeight: 30
        color: primary ? (mouseArea.containsMouse ? Theme.accentBlueHover : Theme.accentBlue)
                       : mouseArea.containsMouse ? Theme.bgButtonHover : "transparent"
        border.color: primary ? Theme.accentBlueHover
                              : success ? Theme.statusGreen
                              : warning ? Theme.statusYellow
                              : danger ? Theme.statusRed
                              : Theme.borderColor
        border.width: 1
        radius: 3

        Text {
            anchors.centerIn: parent
            text: buttonRoot.text
            color: primary ? "white"
                           : success ? Theme.statusGreen
                           : warning ? Theme.statusYellow
                           : danger ? Theme.statusRed
                           : Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            elide: Text.ElideRight
        }

        MouseArea {
            id: mouseArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: buttonRoot.clicked()
        }
    }

    component CheckBoxLine: CheckBox {
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSizeNormal
        contentItem: Text {
            text: parent.text
            color: Theme.textPrimary
            font: parent.font
            verticalAlignment: Text.AlignVCenter
            leftPadding: parent.indicator.width + parent.spacing
        }
    }

    component JointInput: RowLayout {
        property string label: ""
        property int jointIndex: -1
        property string value: ""

        Layout.fillWidth: true

        Text {
            text: parent.label
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            Layout.preferredWidth: 34
        }

        TextField {
            text: parent.value
            selectByMouse: true
            horizontalAlignment: TextInput.AlignRight
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            Layout.fillWidth: true
            Layout.preferredHeight: 28
            background: Rectangle {
                color: Theme.bgInput
                border.color: Theme.borderColor
            }
            onEditingFinished: {
                if (typeof simulationBridge !== "undefined" && parent.jointIndex >= 0) {
                    var numeric = Number(text)
                    if (!isNaN(numeric))
                        simulationBridge.setJointValue(parent.jointIndex, numeric)
                }
            }
        }
    }

    component ParamInput: RowLayout {
        property string label: ""
        property string value: ""
        property string unit: ""

        width: parent.width
        spacing: 8

        Text {
            text: parent.label
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            Layout.preferredWidth: 78
        }

        TextField {
            text: parent.value
            color: Theme.textPrimary
            horizontalAlignment: TextInput.AlignRight
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            Layout.fillWidth: true
            Layout.preferredHeight: 28
            background: Rectangle {
                color: Theme.bgInput
                border.color: Theme.borderColor
            }
        }

        Text {
            text: parent.unit
            color: Theme.textSecondary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            horizontalAlignment: Text.AlignRight
            Layout.preferredWidth: 38
        }
    }

    component JogAxis: RowLayout {
        property string axis: ""

        Layout.fillWidth: true
        Layout.preferredHeight: 30
        spacing: 4

        PanelButton { text: "-"; Layout.preferredWidth: 28 }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            color: Theme.bgInput
            border.color: Theme.borderColor

            Text {
                anchors.centerIn: parent
                text: parent.parent.axis
                color: Theme.textPrimary
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeNormal
            }
        }

        PanelButton { text: "+"; Layout.preferredWidth: 28 }
    }

    component SettingSlider: RowLayout {
        id: settingSliderRoot

        property string label: ""
        property int value: 0
        property real displayValue: value
        property real normalizedValue: Math.max(0, Math.min(1, displayValue / 100))

        width: parent.width
        height: 42
        spacing: 10
        clip: true

        Text {
            text: parent.label
            color: Theme.textPrimary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            Layout.preferredWidth: 42
        }

        Item {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: 1
            Layout.preferredHeight: 42
            clip: true

            Rectangle {
                id: sliderTrack

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                height: 4
                radius: 2
                color: Theme.bgInput

                Rectangle {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: parent.width * settingSliderRoot.normalizedValue
                    radius: 2
                    color: Theme.accentBlueLight
                }
            }

            Rectangle {
                id: sliderHandle

                width: 10
                height: 22
                radius: 2
                color: Theme.accentBlueLight
                x: Math.max(0, Math.min(parent.width - width, sliderTrack.width * settingSliderRoot.normalizedValue - width / 2))
                y: Math.round((parent.height - height) / 2)
            }

            MouseArea {
                id: sliderDragArea

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                preventStealing: true

                function updateFromMouse(mouseX) {
                    var clamped = Math.max(0, Math.min(width, mouseX))
                    settingSliderRoot.displayValue = Math.round(clamped / Math.max(1, width) * 100)
                }

                onPressed: updateFromMouse(mouse.x)
                onPositionChanged: {
                    if (pressed)
                        updateFromMouse(mouse.x)
                }
            }

            Rectangle {
                id: dragValueBubble

                width: 38
                height: 20
                radius: 3
                visible: sliderDragArea.pressed
                color: Theme.accentBlue
                border.color: Theme.accentBlueLight
                x: Math.max(0, Math.min(parent.width - width, sliderTrack.width * settingSliderRoot.normalizedValue - width / 2))
                y: 0

                Text {
                    anchors.centerIn: parent
                    text: Math.round(settingSliderRoot.displayValue)
                    color: "white"
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeSmall
                }
            }
        }

        Text {
            text: Math.round(settingSliderRoot.displayValue)
            opacity: sliderDragArea.pressed ? 0 : 1
            color: Theme.textSecondary
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeSmall
            horizontalAlignment: Text.AlignRight
            Layout.preferredWidth: 32
        }
    }

    component AxisMonitorRow: RowLayout {
        property string axis: ""
        property string coord: ""
        property string speed: ""
        property bool header: false

        width: parent.width
        height: 24

        Text { text: axis; color: header ? Theme.textSecondary : Theme.textPrimary; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSizeNormal; horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true }
        Text { text: coord; color: header ? Theme.textSecondary : Theme.textPrimary; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSizeNormal; horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true }
        Text { text: speed; color: header ? Theme.textSecondary : Theme.textPrimary; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSizeNormal; horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true }
    }
}
