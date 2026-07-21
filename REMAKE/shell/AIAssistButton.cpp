#include "shell/AIAssistButton.h"

#include <QEnterEvent>
#include <QEasingCurve>
#include <QFontMetricsF>
#include <QPainter>
#include <QPaintEvent>
#include <QPropertyAnimation>
#include <QVariant>

namespace newvisi {

namespace {

constexpr int kCollapsedWidth = 32;
constexpr int kExpandedWidth = 85;
constexpr int kButtonHeight = 32;

} // namespace

AIAssistButton::AIAssistButton(QWidget *parent)
    : QAbstractButton(parent)
    , m_widthAnimation(new QPropertyAnimation(this, "animatedWidth", this))
    , m_backgroundAnimation(new QPropertyAnimation(this, "backgroundColor", this))
    , m_scaleAnimation(new QPropertyAnimation(this, "pressScale", this))
    , m_rotationAnimation(new QPropertyAnimation(this, "iconRotation", this))
    , m_primaryColorAnimation(new QPropertyAnimation(this, "iconPrimaryColor", this))
    , m_secondaryColorAnimation(new QPropertyAnimation(this, "iconSecondaryColor", this))
    , m_textOffsetAnimation(new QPropertyAnimation(this, "textOffset", this))
    , m_textOpacityAnimation(new QPropertyAnimation(this, "textOpacity", this))
{
    setText(QStringLiteral("AI辅助"));
    setToolTip(text());
    setCursor(Qt::PointingHandCursor);
    setFocusPolicy(Qt::NoFocus);
    setSizePolicy(QSizePolicy::Fixed, QSizePolicy::Fixed);
    setFixedSize(kCollapsedWidth, kButtonHeight);

    connect(this, &QAbstractButton::pressed, this, [this] {
        animate(m_backgroundAnimation, QColor(QStringLiteral("#444444")), 400);
        animate(m_scaleAnimation, 0.95, 100);
    });
    connect(this, &QAbstractButton::released, this, [this] {
        animate(m_backgroundAnimation,
                m_hovered ? QColor(QStringLiteral("#333333")) : QColor(Qt::transparent),
                400);
        animate(m_scaleAnimation, 1.0, 100);
    });
}

QSize AIAssistButton::sizeHint() const
{
    return QSize(m_animatedWidth, kButtonHeight);
}

QSize AIAssistButton::minimumSizeHint() const
{
    return QSize(kCollapsedWidth, kButtonHeight);
}

void AIAssistButton::enterEvent(QEnterEvent *event)
{
    m_hovered = true;
    setHoveredAppearance(true);
    QAbstractButton::enterEvent(event);
}

void AIAssistButton::leaveEvent(QEvent *event)
{
    m_hovered = false;
    setHoveredAppearance(false);
    QAbstractButton::leaveEvent(event);
}

void AIAssistButton::paintEvent(QPaintEvent *event)
{
    Q_UNUSED(event)

    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing, true);
    painter.setClipRect(rect());
    painter.translate(width() / 2.0, height() / 2.0);
    painter.scale(m_pressScale, m_pressScale);
    painter.translate(-width() / 2.0, -height() / 2.0);

    painter.setPen(Qt::NoPen);
    painter.setBrush(m_backgroundColor);
    painter.drawRoundedRect(QRectF(0.0, 0.0, width(), height()), 16.0, 16.0);

    painter.save();
    painter.translate(16.0, 16.0);
    painter.rotate(m_iconRotation);
    painter.scale(22.0 / 32.0, 22.0 / 32.0);
    painter.translate(-16.0, -16.0);

    const QPolygonF upperLeft({QPointF(3, 9), QPointF(15, 2),
                               QPointF(15, 16), QPointF(3, 23)});
    const QPolygonF lowerLeft({QPointF(3, 23), QPointF(15, 16), QPointF(15, 30)});
    const QPolygonF upperRight({QPointF(29, 9), QPointF(17, 16), QPointF(17, 2)});
    const QPolygonF lowerRight({QPointF(29, 23), QPointF(17, 30),
                                QPointF(17, 16), QPointF(29, 9)});

    painter.setBrush(m_iconPrimaryColor);
    painter.drawPolygon(upperLeft);
    painter.drawPolygon(lowerRight);
    painter.setBrush(m_iconSecondaryColor);
    painter.drawPolygon(lowerLeft);
    painter.drawPolygon(upperRight);
    painter.restore();

    QFont textFont = font();
    textFont.setPixelSize(13);
    textFont.setBold(true);
    painter.setFont(textFont);
    QColor textColor(QStringLiteral("#FFFFFF"));
    textColor.setAlphaF(m_textOpacity);
    painter.setPen(textColor);
    const QFontMetricsF metrics(textFont);
    const qreal baseline = (height() - metrics.height()) / 2.0 + metrics.ascent();
    painter.drawText(QPointF(32.0 + m_textOffset, baseline), text());
}

void AIAssistButton::setHoveredAppearance(bool hovered)
{
    animate(m_widthAnimation, hovered ? kExpandedWidth : kCollapsedWidth,
            400, QEasingCurve(QEasingCurve::OutBack));
    animate(m_backgroundAnimation,
            isDown() ? QColor(QStringLiteral("#444444"))
                     : (hovered ? QColor(QStringLiteral("#333333"))
                                : QColor(Qt::transparent)),
            400);
    animate(m_rotationAnimation, hovered ? -360.0 : 0.0,
            600, QEasingCurve(QEasingCurve::OutBack));
    animate(m_primaryColorAnimation,
            hovered ? QColor(QStringLiteral("#29B6F6"))
                    : QColor(QStringLiteral("#FFFFFF")),
            400);
    animate(m_secondaryColorAnimation,
            hovered ? QColor(QStringLiteral("#0277BD"))
                    : QColor(QStringLiteral("#CFD8DC")),
            400);
    animate(m_textOffsetAnimation, hovered ? 0.0 : -10.0, 400);
    animate(m_textOpacityAnimation, hovered ? 1.0 : 0.0, 300);
}

void AIAssistButton::animate(QPropertyAnimation *animation, const QVariant &endValue,
                             int duration, const QEasingCurve &easing)
{
    animation->stop();
    animation->setStartValue(property(animation->propertyName().constData()));
    animation->setEndValue(endValue);
    animation->setDuration(duration);
    animation->setEasingCurve(easing);
    animation->start();
}

void AIAssistButton::setAnimatedWidth(int width)
{
    width = qMax(1, width);
    if (m_animatedWidth == width) return;
    m_animatedWidth = width;
    setFixedWidth(width);
    updateGeometry();
}

void AIAssistButton::setBackgroundColor(const QColor &color)
{
    if (m_backgroundColor == color) return;
    m_backgroundColor = color;
    update();
}

void AIAssistButton::setPressScale(qreal scale)
{
    if (qFuzzyCompare(m_pressScale, scale)) return;
    m_pressScale = scale;
    update();
}

void AIAssistButton::setIconRotation(qreal degrees)
{
    if (qFuzzyCompare(m_iconRotation, degrees)) return;
    m_iconRotation = degrees;
    update();
}

void AIAssistButton::setIconPrimaryColor(const QColor &color)
{
    if (m_iconPrimaryColor == color) return;
    m_iconPrimaryColor = color;
    update();
}

void AIAssistButton::setIconSecondaryColor(const QColor &color)
{
    if (m_iconSecondaryColor == color) return;
    m_iconSecondaryColor = color;
    update();
}

void AIAssistButton::setTextOffset(qreal offset)
{
    if (qFuzzyCompare(m_textOffset, offset)) return;
    m_textOffset = offset;
    update();
}

void AIAssistButton::setTextOpacity(qreal opacity)
{
    if (qFuzzyCompare(m_textOpacity, opacity)) return;
    m_textOpacity = opacity;
    update();
}

} // namespace newvisi
