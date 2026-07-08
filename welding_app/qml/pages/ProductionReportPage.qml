import QtQuick 2.15
import QtQuick.Layouts 1.15
import theme 1.0

Rectangle {
    id: root

    property string selectedReport: "day"
    property string reportTitle: selectedReport === "day" ? "生产日报报表" : "生产月报报表"

    color: "#07111b"

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 80
            color: "#080f17"
            border.color: "#2a3f52"

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 8
                anchors.rightMargin: 12
                spacing: 16

                RowLayout {
                    spacing: 6

                    ReportTab {
                        text: "生产日报"
                        active: root.selectedReport === "day"
                        onClicked: root.selectedReport = "day"
                    }

                    ReportTab {
                        text: "生产月报"
                        active: root.selectedReport === "month"
                        onClicked: root.selectedReport = "month"
                    }
                }

                Item { Layout.fillWidth: true }

                ColumnLayout {
                    Layout.preferredWidth: 420
                    spacing: 8

                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: root.reportTitle
                        color: "white"
                        font.family: Theme.fontFamily
                        font.pixelSize: 18
                        font.bold: true
                    }

                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "当前时间: " + (appBridge.currentTime.length >= 19 ? appBridge.currentTime.substring(11, 19) : appBridge.currentTime)
                        color: Theme.textPrimary
                        font.family: Theme.fontFamily
                        font.pixelSize: Theme.fontSizeNormal
                    }
                }

                Item { Layout.fillWidth: true }

                RowLayout {
                    spacing: 6
                    ReportAction { text: "清空"; onClicked: deviceBridge.requestAction("report-clear-" + root.selectedReport) }
                    ReportAction { text: "打印"; onClicked: deviceBridge.requestAction("report-print-" + root.selectedReport) }
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            columns: 3
            columnSpacing: 10
            rowSpacing: 10

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 710
                spacing: 10

                BarPanel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    title: "焊接长度统计表"
                    legend: "累计焊接长度/m"
                    valueRole: "lengthValue"
                    percentRole: "lengthPercent"
                    decimals: 2
                }

                BarPanel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    title: "焊接数量统计表"
                    legend: "累计焊缝数量/条"
                    valueRole: "countValue"
                    percentRole: "countPercent"
                    decimals: 0
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 640
                spacing: 10

                DonutPanel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    title: "焊接长度统计图"
                    flatText: "平焊缝 81.4%"
                    verticalText: "立焊缝 18.6%"
                    flatRatio: 0.814
                }

                DonutPanel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    title: "焊接数量统计图"
                    flatText: "平焊缝 70.0%"
                    verticalText: "立焊缝 30.0%"
                    flatRatio: 0.70
                }
            }

            StatsPanel {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 525
            }
        }
    }

    component PanelFrame: Rectangle {
        color: "#0b141d"
        border.color: "#165a86"
        radius: 4
    }

    component BarPanel: PanelFrame {
        property string title: ""
        property string legend: ""
        property string valueRole: ""
        property string percentRole: ""
        property int decimals: 0

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: title
                color: "white"
                font.family: Theme.fontFamily
                font.pixelSize: Theme.fontSizeLarge
                font.bold: true
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Rectangle {
                    Layout.preferredWidth: 10
                    Layout.preferredHeight: 10
                    radius: 2
                    color: "#35cbbd"
                }

                Text {
                    text: legend
                    color: "white"
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeSmall
                }
            }

            Item {
                id: chart
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 180

                readonly property real leftAxis: 42
                readonly property real bottomAxis: 30
                readonly property real topPad: 8

                Repeater {
                    model: 5
                    delegate: Item {
                        width: chart.width
                        height: 18
                        y: chart.topPad + index * ((chart.height - chart.bottomAxis - chart.topPad) / 4) - 9

                        Text {
                            anchors.right: gridLine.left
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: (100 - index * 25).toFixed(1)
                            color: "#d7ecfa"
                            font.family: Theme.fontFamily
                            font.pixelSize: Theme.fontSizeSmall
                        }

                        Rectangle {
                            id: gridLine
                            anchors.left: parent.left
                            anchors.leftMargin: chart.leftAxis
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            height: index === 4 ? 2 : 1
                            color: "#294257"
                        }
                    }
                }

                RowLayout {
                    anchors.left: parent.left
                    anchors.leftMargin: chart.leftAxis
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.topMargin: chart.topPad
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: chart.bottomAxis
                    spacing: 0

                    Repeater {
                        model: reportBarModel
                        delegate: Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            readonly property int percentValue: percentRole === "lengthPercent" ? model.lengthPercent : model.countPercent
                            readonly property string displayValue: valueRole === "lengthValue" ? model.lengthValue : model.countValue

                            Text {
                                id: barValue
                                anchors.horizontalCenter: bar.horizontalCenter
                                anchors.bottom: bar.top
                                anchors.bottomMargin: 4
                                text: displayValue
                                color: "white"
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontSizeSmall
                            }

                            Rectangle {
                                id: bar
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.bottom: parent.bottom
                                width: 56
                                height: Math.max(10, parent.height * percentValue / 100)
                                color: "#35cbbd"
                                radius: 4
                            }

                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.top: parent.bottom
                                anchors.topMargin: 6
                                text: model.label
                                color: "white"
                                font.family: Theme.fontFamily
                                font.pixelSize: Theme.fontSizeSmall
                            }
                        }
                    }
                }
            }
        }
    }

    component DonutPanel: PanelFrame {
        property string title: ""
        property string flatText: ""
        property string verticalText: ""
        property real flatRatio: 0.7

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: title
                color: "white"
                font.family: Theme.fontFamily
                font.bold: true
                font.pixelSize: Theme.fontSizeLarge
            }

            Canvas {
                Layout.alignment: Qt.AlignHCenter
                Layout.fillHeight: true
                Layout.preferredWidth: Math.min(parent.width - 36, 280)
                Layout.preferredHeight: Layout.preferredWidth
                onPaint: {
                    var ctx = getContext("2d")
                    var cx = width / 2
                    var cy = height / 2
                    var r = Math.min(width, height) * 0.34
                    var start = -Math.PI / 2
                    var split = start + Math.PI * 2 * flatRatio
                    ctx.clearRect(0, 0, width, height)
                    ctx.lineWidth = r * 0.42
                    ctx.lineCap = "butt"
                    ctx.beginPath()
                    ctx.strokeStyle = "#6ec8f0"
                    ctx.arc(cx, cy, r, start, split)
                    ctx.stroke()
                    ctx.beginPath()
                    ctx.strokeStyle = "#1e5a8c"
                    ctx.arc(cx, cy, r, split, start + Math.PI * 2)
                    ctx.stroke()
                }
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                Component.onCompleted: requestPaint()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 10
                Layout.rightMargin: 10
                spacing: 18

                LegendLabel {
                    Layout.fillWidth: true
                    markerColor: "#6ec8f0"
                    text: flatText
                }

                LegendLabel {
                    Layout.fillWidth: true
                    markerColor: "#1e5a8c"
                    text: verticalText
                }
            }
        }
    }

    component StatsPanel: PanelFrame {
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 10

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 28
                color: "#071018"

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 8
                    text: "信息统计"
                    color: "white"
                    font.family: Theme.fontFamily
                    font.bold: true
                    font.pixelSize: Theme.fontSizeLarge
                }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 10
                rowSpacing: 10

                Repeater {
                    model: reportStatsModel
                    StatCard {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 62
                        label: model.label
                        value: model.value
                        unit: model.unit
                    }
                }
            }

            Item { Layout.fillHeight: true }
        }
    }

    component LegendLabel: RowLayout {
        property color markerColor: "#ffffff"
        property string text: ""

        spacing: 7

        Rectangle {
            Layout.preferredWidth: 10
            Layout.preferredHeight: 10
            radius: 2
            color: markerColor
        }

        Text {
            text: parent.text
            color: "white"
            font.family: Theme.fontFamily
            font.pixelSize: Theme.fontSizeNormal
            font.bold: true
            elide: Text.ElideRight
        }
    }

    component StatCard: Rectangle {
        property string label: ""
        property string value: ""
        property string unit: ""

        color: "#0f1a26"
        border.color: "#243746"
        radius: 3

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 10
            spacing: 5

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 18
                color: "#071018"

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 4
                    text: label
                    color: "#9db4c8"
                    font.family: Theme.fontFamily
                    font.pixelSize: Theme.fontSizeNormal
                    elide: Text.ElideRight
                }
            }

            Text {
                Layout.fillWidth: true
                text: value + " " + unit
                color: "white"
                font.family: Theme.fontFamily
                font.pixelSize: 18
                font.bold: true
                elide: Text.ElideRight
            }
        }
    }

    component ReportTab: Rectangle {
        property string text: ""
        property bool active: false
        signal clicked()

        Layout.preferredWidth: 86
        Layout.preferredHeight: 48
        color: active ? "#123d56" : "#0f2230"
        border.color: active ? "#28a6df" : "#2a4a62"
        radius: 2

        Text {
            anchors.centerIn: parent
            text: parent.text
            color: active ? "white" : "#b8ccdd"
            font.family: Theme.fontFamily
            font.bold: true
            font.pixelSize: Theme.fontSizeNormal
        }

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }

    component ReportAction: Rectangle {
        property string text: ""
        signal clicked()

        Layout.preferredWidth: 86
        Layout.preferredHeight: 46
        color: mouse.containsMouse ? "#152a3d" : "transparent"
        border.color: "#4a6d88"
        radius: 2

        Text {
            anchors.centerIn: parent
            text: parent.text
            color: "white"
            font.family: Theme.fontFamily
            font.bold: true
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
