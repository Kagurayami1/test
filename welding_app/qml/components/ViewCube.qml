import QtQuick 2.15
import theme 1.0

Rectangle {
    id: root

    property real azimuth: 135
    property real elevation: -22
    readonly property real azimuthRadians: azimuth * Math.PI / 180
    readonly property real elevationRadians: elevation * Math.PI / 180
    readonly property real originX: width / 2
    readonly property real originY: 47
    readonly property real axisLength: 29

    // Project the world-space basis onto the free camera's screen plane.
    readonly property real xAxisDx: -Math.sin(azimuthRadians)
    readonly property real xAxisDy: Math.sin(elevationRadians) * Math.cos(azimuthRadians)
    readonly property real yAxisDx: Math.cos(azimuthRadians)
    readonly property real yAxisDy: Math.sin(elevationRadians) * Math.sin(azimuthRadians)
    readonly property real zAxisDx: 0
    readonly property real zAxisDy: -Math.cos(elevationRadians)

    readonly property real xTipX: originX + xAxisDx * axisLength
    readonly property real xTipY: originY + xAxisDy * axisLength
    readonly property real yTipX: originX + yAxisDx * axisLength
    readonly property real yTipY: originY + yAxisDy * axisLength
    readonly property real zTipX: originX + zAxisDx * axisLength
    readonly property real zTipY: originY + zAxisDy * axisLength

    onAzimuthChanged: axes.requestPaint()
    onElevationChanged: axes.requestPaint()

    width: 92
    height: 92
    color: "#b31e1e1e"
    border.color: Theme.borderColor
    border.width: 1
    radius: 4

    Canvas {
        id: axes
        anchors.fill: parent

        function drawArrow(ctx, x1, y1, x2, y2, color) {
            var length = Math.hypot(x2 - x1, y2 - y1)
            if (length < 4) {
                ctx.fillStyle = color
                ctx.beginPath()
                ctx.arc(x1, y1, 3, 0, Math.PI * 2)
                ctx.fill()
                return
            }
            var angle = Math.atan2(y2 - y1, x2 - x1)
            var head = 6
            ctx.strokeStyle = color
            ctx.fillStyle = color
            ctx.lineWidth = 2
            ctx.beginPath()
            ctx.moveTo(x1, y1)
            ctx.lineTo(x2, y2)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(x2, y2)
            ctx.lineTo(x2 - head * Math.cos(angle - Math.PI / 6),
                       y2 - head * Math.sin(angle - Math.PI / 6))
            ctx.lineTo(x2 - head * Math.cos(angle + Math.PI / 6),
                       y2 - head * Math.sin(angle + Math.PI / 6))
            ctx.closePath()
            ctx.fill()
        }

        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            drawArrow(ctx, root.originX, root.originY, root.xTipX, root.xTipY, "#ff5b5b")
            drawArrow(ctx, root.originX, root.originY, root.yTipX, root.yTipY, "#54d477")
            drawArrow(ctx, root.originX, root.originY, root.zTipX, root.zTipY, "#4da3ff")
            ctx.fillStyle = Theme.textPrimary
            ctx.beginPath()
            ctx.arc(root.originX, root.originY, 3, 0, Math.PI * 2)
            ctx.fill()
        }
    }

    AxisLabel {
        text: "X"
        color: "#ff5b5b"
        x: root.labelX(root.xTipX, implicitWidth)
        y: root.labelY(root.xTipY, implicitHeight)
    }
    AxisLabel {
        text: "Y"
        color: "#54d477"
        x: root.labelX(root.yTipX, implicitWidth)
        y: root.labelY(root.yTipY, implicitHeight)
    }
    AxisLabel {
        text: "Z"
        color: "#4da3ff"
        x: root.labelX(root.zTipX, implicitWidth)
        y: root.labelY(root.zTipY, implicitHeight)
    }

    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 3
        text: Math.round(root.normalizedDegrees(root.azimuth)) + "° / "
              + Math.round(root.elevation) + "°"
        color: Theme.textSecondary
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSizeSmall
    }

    function normalizedDegrees(value) {
        var normalized = value % 360
        return normalized < 0 ? normalized + 360 : normalized
    }

    function labelX(tip, labelWidth) {
        return Math.max(2, Math.min(width - labelWidth - 2, tip - labelWidth / 2))
    }

    function labelY(tip, labelHeight) {
        return Math.max(1, Math.min(66 - labelHeight, tip - labelHeight / 2))
    }

    component AxisLabel: Text {
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSizeSmall
        font.bold: true
    }
}
