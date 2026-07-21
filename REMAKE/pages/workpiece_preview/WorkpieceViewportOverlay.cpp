#include "pages/workpiece_preview/WorkpieceViewportOverlay.h"

#include <QMouseEvent>
#include <QPainter>
#include <QPaintEvent>

#include <algorithm>
#include <array>
#include <cmath>

namespace newvisi {
namespace {

constexpr int OverlayWidth = 132;
constexpr int OverlayHeight = 144;
constexpr int OverlayMargin = 14;
constexpr double AxisLength = 42.0;
constexpr double PositiveRadius = 10.0;
constexpr double NegativeRadius = 8.5;
constexpr double ProjectionEpsilon = 0.08;

QColor axisColor(int axis)
{
    static const std::array<QColor, 3> colors = {
        QColor(QStringLiteral("#ef4056")),
        QColor(QStringLiteral("#80c41c")),
        QColor(QStringLiteral("#2f8ee5"))
    };
    return colors.at(size_t(axis));
}

int directionAxis(GeometryViewDirection direction)
{
    switch (direction) {
    case GeometryViewDirection::PositiveX:
    case GeometryViewDirection::NegativeX:
        return 0;
    case GeometryViewDirection::PositiveY:
    case GeometryViewDirection::NegativeY:
        return 1;
    case GeometryViewDirection::PositiveZ:
    case GeometryViewDirection::NegativeZ:
        return 2;
    }
    return 0;
}

bool isPositive(GeometryViewDirection direction)
{
    return direction == GeometryViewDirection::PositiveX
           || direction == GeometryViewDirection::PositiveY
           || direction == GeometryViewDirection::PositiveZ;
}

QString directionLabel(GeometryViewDirection direction)
{
    switch (direction) {
    case GeometryViewDirection::PositiveX: return QStringLiteral("X");
    case GeometryViewDirection::NegativeX: return QStringLiteral("-X");
    case GeometryViewDirection::PositiveY: return QStringLiteral("Y");
    case GeometryViewDirection::NegativeY: return QStringLiteral("-Y");
    case GeometryViewDirection::PositiveZ: return QStringLiteral("Z");
    case GeometryViewDirection::NegativeZ: return QStringLiteral("-Z");
    }
    return {};
}

QVector3D worldAxis(int axis)
{
    if (axis == 0) return QVector3D(1.0F, 0.0F, 0.0F);
    if (axis == 1) return QVector3D(0.0F, 1.0F, 0.0F);
    return QVector3D(0.0F, 0.0F, 1.0F);
}

QVector3D directionVector(GeometryViewDirection direction)
{
    QVector3D vector = worldAxis(directionAxis(direction));
    return isPositive(direction) ? vector : -vector;
}

} // namespace

WorkpieceViewportOverlay::WorkpieceViewportOverlay(QWidget *parent)
    : QFrame(parent)
{
    setObjectName(QStringLiteral("geometryViewControlOverlay"));
    setFixedSize(OverlayWidth, OverlayHeight);
    setAttribute(Qt::WA_NoSystemBackground);
    setAttribute(Qt::WA_TranslucentBackground);
    setAutoFillBackground(false);
    setMouseTracking(true);
    setFocusPolicy(Qt::NoFocus);
    hide();
}

void WorkpieceViewportOverlay::setSceneAvailable(bool available)
{
    if (m_sceneAvailable == available) return;
    m_sceneAvailable = available;
    refreshVisibility();
}

void WorkpieceViewportOverlay::setViewportActive(bool active)
{
    if (m_viewportActive == active) return;
    m_viewportActive = active;
    refreshVisibility();
}

void WorkpieceViewportOverlay::setCameraViewState(
    const VtkCameraViewState &state)
{
    if (!state.right.isNull()) m_cameraRight = state.right.normalized();
    if (!state.up.isNull()) m_cameraUp = state.up.normalized();
    const QVector3D cameraBack = QVector3D::crossProduct(m_cameraRight,
                                                         m_cameraUp);
    if (!cameraBack.isNull()) m_cameraBack = cameraBack.normalized();
    m_azimuthDegrees = state.azimuthDegrees;
    m_elevationDegrees = state.elevationDegrees;
    update();
}

void WorkpieceViewportOverlay::setFramesPerSecond(int framesPerSecond)
{
    if (m_framesPerSecond == framesPerSecond) return;
    m_framesPerSecond = framesPerSecond;
    update();
    emit framesPerSecondChanged(framesPerSecond);
}

void WorkpieceViewportOverlay::syncGeometry(const QRect &viewportRect)
{
    move(viewportRect.left() + OverlayMargin,
         viewportRect.top() + OverlayMargin);
    raise();
}

QString WorkpieceViewportOverlay::framesPerSecondText() const
{
    return m_framesPerSecond < 0
        ? QStringLiteral("FPS: --")
        : QStringLiteral("FPS: %1").arg(m_framesPerSecond);
}

QString WorkpieceViewportOverlay::hoveredDirectionLabel() const
{
    return m_hasHoveredDirection ? directionLabel(m_hoveredDirection) : QString();
}

QPointF WorkpieceViewportOverlay::directionCenter(
    GeometryViewDirection direction) const
{
    const QVector3D direction3d = directionVector(direction);
    const QPointF projected(QVector3D::dotProduct(direction3d, m_cameraRight),
                            -QVector3D::dotProduct(direction3d, m_cameraUp));
    return QPointF(OverlayWidth / 2.0, 50.0) + projected * AxisLength;
}

QRect WorkpieceViewportOverlay::directionHitRect(
    GeometryViewDirection direction) const
{
    const QPointF center = directionCenter(direction);
    constexpr int hitRadius = 14;
    return QRect(qRound(center.x()) - hitRadius,
                 qRound(center.y()) - hitRadius,
                 hitRadius * 2, hitRadius * 2);
}

bool WorkpieceViewportOverlay::directionVisible(
    GeometryViewDirection direction) const
{
    const QPointF projected = directionCenter(direction)
                              - QPointF(OverlayWidth / 2.0, 50.0);
    if (std::hypot(projected.x(), projected.y()) >= ProjectionEpsilon * AxisLength) {
        return true;
    }
    return cameraDepth(direction) >= 0.0;
}

bool WorkpieceViewportOverlay::directionConnectsToOrigin(
    GeometryViewDirection direction) const
{
    return isPositive(direction) && directionVisible(direction);
}

void WorkpieceViewportOverlay::paintEvent(QPaintEvent *event)
{
    Q_UNUSED(event)
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing, true);

    const QPointF origin(OverlayWidth / 2.0, 50.0);
    const std::array<GeometryViewDirection, 3> positives = {
        GeometryViewDirection::PositiveX,
        GeometryViewDirection::PositiveY,
        GeometryViewDirection::PositiveZ
    };

    for (GeometryViewDirection direction : positives) {
        if (!directionConnectsToOrigin(direction)) continue;
        QColor color = axisColor(directionAxis(direction));
        color.setAlpha(185);
        painter.setPen(QPen(color, 2.0));
        painter.drawLine(origin, directionCenter(direction));
    }

    painter.setPen(Qt::NoPen);
    painter.setBrush(QColor(225, 225, 225, 205));
    painter.drawEllipse(origin, 3.5, 3.5);

    std::array<GeometryViewDirection, 6> directions = {
        GeometryViewDirection::PositiveX,
        GeometryViewDirection::NegativeX,
        GeometryViewDirection::PositiveY,
        GeometryViewDirection::NegativeY,
        GeometryViewDirection::PositiveZ,
        GeometryViewDirection::NegativeZ
    };
    std::sort(directions.begin(), directions.end(), [this](auto first, auto second) {
        return cameraDepth(first) < cameraDepth(second);
    });
    painter.setFont(QFont(QStringLiteral("Segoe UI"), 8, QFont::DemiBold));
    for (GeometryViewDirection direction : directions) {
        if (!directionVisible(direction)) continue;
        QColor color = axisColor(directionAxis(direction));
        const QPointF center = directionCenter(direction);
        const bool pressed = m_directionPressed && m_pressedDirection == direction;
        if (pressed) color = color.lighter(125);
        const bool centerFacing = (center - origin).manhattanLength() < 1.0;
        const bool filled = isPositive(direction) || centerFacing;
        const double radius = filled ? PositiveRadius : NegativeRadius;
        if (filled) {
            color.setAlpha(205);
            painter.setPen(QPen(color.lighter(118), 1.0));
            painter.setBrush(color);
        } else {
            QColor outline = color;
            outline.setAlpha(205);
            QColor fill = color;
            fill.setAlpha(48);
            painter.setPen(QPen(outline, 1.7));
            painter.setBrush(fill);
        }
        painter.drawEllipse(center, radius, radius);
        if (isPositive(direction) || centerFacing) {
            painter.setPen(QColor(25, 25, 28, 225));
            painter.drawText(QRectF(center.x() - radius,
                                    center.y() - radius,
                                    radius * 2.0,
                                    radius * 2.0),
                             Qt::AlignCenter, directionLabel(direction));
        }
    }

    if (m_hasHoveredDirection && !isPositive(m_hoveredDirection)) {
        const QString label = directionLabel(m_hoveredDirection);
        const QPointF center = directionCenter(m_hoveredDirection);
        QRectF labelRect(center.x() + 10.0, center.y() - 20.0, 30.0, 18.0);
        if (labelRect.right() > width() - 2.0) labelRect.moveRight(center.x() - 10.0);
        if (labelRect.left() < 2.0) labelRect.moveLeft(center.x() + 10.0);
        painter.setPen(Qt::NoPen);
        painter.setBrush(QColor(20, 22, 26, 205));
        painter.drawRoundedRect(labelRect, 5.0, 5.0);
        painter.setPen(QColor(235, 235, 238, 230));
        painter.drawText(labelRect, Qt::AlignCenter, label);
    }

    painter.setPen(Qt::NoPen);
    painter.setBrush(QColor(24, 24, 26, 185));
    painter.drawRoundedRect(QRectF(20.0, 116.0, 92.0, 22.0), 11.0, 11.0);
    painter.setPen(QColor(QStringLiteral("#e2e2e2")));
    painter.setFont(QFont(QStringLiteral("Segoe UI"), 8, QFont::DemiBold));
    painter.drawText(QRect(20, 116, 92, 22), Qt::AlignCenter,
                     framesPerSecondText());
}

void WorkpieceViewportOverlay::mousePressEvent(QMouseEvent *event)
{
    bool hit = false;
    const GeometryViewDirection direction = directionAt(
        event->position().toPoint(), &hit);
    if (!hit || event->button() != Qt::LeftButton) {
        m_directionPressed = false;
        event->ignore();
        return;
    }
    m_pressedDirection = direction;
    m_directionPressed = true;
    update();
    event->accept();
}

void WorkpieceViewportOverlay::mouseReleaseEvent(QMouseEvent *event)
{
    bool releaseHit = false;
    const GeometryViewDirection released = directionAt(
        event->position().toPoint(), &releaseHit);
    const bool activate = event->button() == Qt::LeftButton
                          && m_directionPressed && releaseHit
                          && released == m_pressedDirection;
    m_directionPressed = false;
    update();
    if (activate) {
        emit viewDirectionRequested(released);
        event->accept();
        return;
    }
    event->ignore();
}

void WorkpieceViewportOverlay::mouseMoveEvent(QMouseEvent *event)
{
    bool hit = false;
    const GeometryViewDirection direction = directionAt(
        event->position().toPoint(), &hit);
    const bool hoverNegative = hit && !isPositive(direction);
    if (m_hasHoveredDirection != hoverNegative
        || (hoverNegative && m_hoveredDirection != direction)) {
        m_hasHoveredDirection = hoverNegative;
        if (hoverNegative) m_hoveredDirection = direction;
        update();
    }
    if (hit) event->accept();
    else event->ignore();
}

void WorkpieceViewportOverlay::leaveEvent(QEvent *event)
{
    m_hasHoveredDirection = false;
    update();
    QFrame::leaveEvent(event);
}

GeometryViewDirection WorkpieceViewportOverlay::directionAt(
    const QPoint &position, bool *hit) const
{
    std::array<GeometryViewDirection, 6> directions = {
        GeometryViewDirection::PositiveX,
        GeometryViewDirection::NegativeX,
        GeometryViewDirection::PositiveY,
        GeometryViewDirection::NegativeY,
        GeometryViewDirection::PositiveZ,
        GeometryViewDirection::NegativeZ
    };
    std::sort(directions.begin(), directions.end(), [this](auto first, auto second) {
        return cameraDepth(first) > cameraDepth(second);
    });
    for (GeometryViewDirection direction : directions) {
        if (!directionVisible(direction)) continue;
        const QPointF delta = QPointF(position) - directionCenter(direction);
        if (std::hypot(delta.x(), delta.y()) <= 14.0) {
            if (hit) *hit = true;
            return direction;
        }
    }
    if (hit) *hit = false;
    return GeometryViewDirection::PositiveX;
}

double WorkpieceViewportOverlay::cameraDepth(
    GeometryViewDirection direction) const
{
    return QVector3D::dotProduct(directionVector(direction), m_cameraBack);
}

void WorkpieceViewportOverlay::refreshVisibility()
{
    const bool visible = m_sceneAvailable && m_viewportActive;
    setVisible(visible);
    if (visible) raise();
}

} // namespace newvisi
