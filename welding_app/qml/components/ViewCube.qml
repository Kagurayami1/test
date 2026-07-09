import QtQuick 2.15
import theme 1.0

Rectangle {
    id: root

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
            var ox = 45
            var oy = 58
            drawArrow(ctx, ox, oy, 76, 70, "#ff5b5b")
            drawArrow(ctx, ox, oy, 18, 73, "#54d477")
            drawArrow(ctx, ox, oy, 45, 18, "#4da3ff")
            ctx.fillStyle = Theme.textPrimary
            ctx.beginPath()
            ctx.arc(ox, oy, 3, 0, Math.PI * 2)
            ctx.fill()
        }
    }

    AxisLabel { text: "X"; color: "#ff5b5b"; x: 77; y: 68 }
    AxisLabel { text: "Y"; color: "#54d477"; x: 8; y: 70 }
    AxisLabel { text: "Z"; color: "#4da3ff"; x: 41; y: 2 }

    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 4
        text: "FRONT"
        color: Theme.textSecondary
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSizeSmall
    }

    component AxisLabel: Text {
        font.family: Theme.fontFamily
        font.pixelSize: Theme.fontSizeSmall
        font.bold: true
    }
}
