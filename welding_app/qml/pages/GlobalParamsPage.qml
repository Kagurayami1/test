import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    property bool weldingPage: appBridge.currentPage === "global-params-welding"

    color: Theme.bgMain

    Loader {
        anchors.fill: parent
        sourceComponent: root.weldingPage ? weldingView : placeholderView
    }

    Component {
        id: weldingView

        ScrollView {
            id: scroll
            anchors.fill: parent
            clip: true
            contentWidth: availableWidth

            ColumnLayout {
                width: scroll.availableWidth
                spacing: 15

                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 15
                    Layout.rightMargin: 15
                    Layout.topMargin: 14
                    spacing: 12

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        RowLayout {
                            spacing: 8

                            Text {
                                text: "●"
                                color: "#ff6b6b"
                                font.pixelSize: 20
                                font.bold: true
                            }

                            Text {
                                text: "焊接参数"
                                color: "white"
                                font.family: Theme.fontFamily
                                font.pixelSize: 22
                                font.bold: true
                            }
                        }

                        Text {
                            text: "配置焊接电流、电压、速度及焊缝相关工艺参数"
                            color: Theme.textSecondary
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontSizeNormal
                        }
                    }

                    ParamButton {
                        text: "恢复默认"
                        onClicked: deviceBridge.resetGlobalParams()
                    }

                    ParamButton {
                        text: "保存设置"
                        primary: true
                        onClicked: deviceBridge.requestAction("save-global-welding-params")
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.leftMargin: 15
                    Layout.rightMargin: 15
                    Layout.preferredHeight: 1
                    color: Theme.borderColor
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.leftMargin: 15
                    Layout.rightMargin: 15
                    Layout.preferredHeight: 36
                    color: Theme.bgToolbar
                    border.color: Theme.borderColor
                    radius: 4

                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 12
                        text: "参数列表"
                        color: "white"
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeLarge
                        font.bold: true
                    }
                }

                GridLayout {
                    id: paramGrid
                    Layout.fillWidth: true
                    Layout.leftMargin: 15
                    Layout.rightMargin: 15
                    Layout.preferredHeight: columns === 2 ? 4 * 92 : 8 * 92
                    columns: width >= 900 ? 2 : 1
                    columnSpacing: 15
                    rowSpacing: 15

                    Repeater {
                        model: globalParamModel
                        ParamCard {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 77
                            title: model.title
                            description: model.description
                            value: model.value
                            unit: model.unit
                            accent: model.accent
                            paramKey: model.key
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.leftMargin: 15
                    Layout.rightMargin: 15
                    Layout.bottomMargin: 18
                    Layout.preferredHeight: 52
                    color: "#102b3d"
                    border.color: Theme.accentBlueLight
                    radius: 4

                    Text {
                        anchors.fill: parent
                        anchors.margins: 12
                        text: "参数说明：修改焊接参数后请点击「保存设置」生效。建议在试焊件上验证参数后再用于正式生产，确保焊接质量与设备安全。"
                        color: Theme.textPrimary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeNormal
                        wrapMode: Text.WordWrap
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }
    }

    Component {
        id: placeholderView

        ColumnLayout {
            anchors.centerIn: parent
            spacing: 14

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: appBridge.currentPageTitle
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: 24
                font.bold: true
            }

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "页面开发中，暂时占位"
                color: Theme.textMuted
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeLarge
            }
        }
    }

    component ParamCard: Rectangle {
        property string title: ""
        property string description: ""
        property string value: ""
        property string unit: ""
        property string accent: "#ffffff"
        property string paramKey: ""

        Layout.preferredHeight: 72
        color: Theme.bgPanel
        border.color: Theme.borderColor
        radius: 6

        RowLayout {
            anchors.fill: parent
            anchors.margins: 15
            spacing: 15

            ImagePlaceholder {
                Layout.preferredWidth: 44
                Layout.preferredHeight: 44
                tone: paramTone
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 5

                Text {
                    text: title
                    color: "white"
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeLarge
                    font.bold: true
                    elide: Text.ElideRight
                }

                Text {
                    text: description
                    color: Theme.textSecondary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeSmall
                    elide: Text.ElideRight
                }
            }

            Item {
                Layout.preferredWidth: 210
                Layout.preferredHeight: 34

                TextField {
                    id: paramInput
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: 86
                    height: 30
                    text: value
                    color: "white"
                    selectByMouse: true
                    horizontalAlignment: TextInput.AlignRight
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                    font.bold: true
                    background: Rectangle {
                        color: Theme.bgMain
                        border.color: Theme.borderColor
                        radius: 4
                    }
                    onEditingFinished: deviceBridge.setGlobalParamValue(paramKey, text)
                }

                Text {
                    anchors.left: paramInput.right
                    anchors.leftMargin: 18
                    anchors.verticalCenter: paramInput.verticalCenter
                    width: 64
                    text: unit
                    color: Theme.textSecondary
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                    elide: Text.ElideRight
                }
            }
        }

        readonly property string paramTone: paramKey.indexOf("voltage") >= 0 || paramKey === "weave_amp"
                                            ? "green"
                                            : (paramKey === "weave_freq"
                                               ? "red"
                                               : (paramKey === "weld_speed" || paramKey === "spot_time" ? "slate" : "teal"))
    }

    component ImagePlaceholder: Rectangle {
        property string tone: "teal"

        color: tone === "red" ? "#2f1014" : (tone === "slate" ? "#22262b" : "#123022")
        border.color: tone === "red" ? "#e53935" : (tone === "slate" ? "#4b5563" : "#2e7d32")
        radius: 5

        Rectangle {
            anchors.fill: parent
            anchors.margins: 5
            color: "#0d1117"
            border.color: tone === "red" ? "#ef5350" : (tone === "slate" ? "#69717a" : "#43a047")
            opacity: 0.9
            radius: 3
        }

        Canvas {
            anchors.fill: parent
            anchors.margins: 8
            onPaint: {
                var ctx = getContext("2d")
                var stroke = tone === "red" ? "#ff8a80" : (tone === "slate" ? "#9ca3af" : "#7bd88f")
                var fill = tone === "red" ? "rgba(255, 138, 128, 0.22)" : (tone === "slate" ? "rgba(156, 163, 175, 0.22)" : "rgba(123, 216, 143, 0.22)")
                ctx.clearRect(0, 0, width, height)
                ctx.strokeStyle = stroke
                ctx.lineWidth = 1.6
                ctx.beginPath()
                ctx.moveTo(2, height - 5)
                ctx.lineTo(width * 0.38, height * 0.52)
                ctx.lineTo(width * 0.55, height * 0.68)
                ctx.lineTo(width - 2, height * 0.22)
                ctx.stroke()
                ctx.fillStyle = fill
                ctx.beginPath()
                ctx.arc(width * 0.25, height * 0.24, 3, 0, Math.PI * 2)
                ctx.fill()
                ctx.strokeRect(0.5, 0.5, width - 1, height - 1)
            }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            Component.onCompleted: requestPaint()
        }
    }

    component ParamButton: Rectangle {
        property string text: ""
        property bool primary: false
        signal clicked()

        Layout.preferredWidth: Math.max(88, label.implicitWidth + 24)
        Layout.preferredHeight: 34
        color: primary ? Theme.accentBlueLight : (mouse.containsMouse ? Theme.bgButtonHover : "transparent")
        border.color: primary ? Theme.accentBlueLight : Theme.borderLight
        radius: 3

        Text {
            id: label
            anchors.centerIn: parent
            text: parent.text
            color: "white"
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
        }

        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }
}
