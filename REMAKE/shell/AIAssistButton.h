#ifndef NEWVISI_AIASSISTBUTTON_H
#define NEWVISI_AIASSISTBUTTON_H

#include <QAbstractButton>
#include <QColor>
#include <QEasingCurve>
#include <QVariant>

class QEnterEvent;
class QEvent;
class QPaintEvent;
class QPropertyAnimation;

namespace newvisi {

class AIAssistButton final : public QAbstractButton
{
    Q_OBJECT
    Q_PROPERTY(int animatedWidth READ animatedWidth WRITE setAnimatedWidth)
    Q_PROPERTY(QColor backgroundColor READ backgroundColor WRITE setBackgroundColor)
    Q_PROPERTY(qreal pressScale READ pressScale WRITE setPressScale)
    Q_PROPERTY(qreal iconRotation READ iconRotation WRITE setIconRotation)
    Q_PROPERTY(QColor iconPrimaryColor READ iconPrimaryColor WRITE setIconPrimaryColor)
    Q_PROPERTY(QColor iconSecondaryColor READ iconSecondaryColor WRITE setIconSecondaryColor)
    Q_PROPERTY(qreal textOffset READ textOffset WRITE setTextOffset)
    Q_PROPERTY(qreal textOpacity READ textOpacity WRITE setTextOpacity)

public:
    explicit AIAssistButton(QWidget *parent = nullptr);

    QSize sizeHint() const override;
    QSize minimumSizeHint() const override;

    int animatedWidth() const noexcept { return m_animatedWidth; }
    QColor backgroundColor() const noexcept { return m_backgroundColor; }
    qreal pressScale() const noexcept { return m_pressScale; }
    qreal iconRotation() const noexcept { return m_iconRotation; }
    QColor iconPrimaryColor() const noexcept { return m_iconPrimaryColor; }
    QColor iconSecondaryColor() const noexcept { return m_iconSecondaryColor; }
    qreal textOffset() const noexcept { return m_textOffset; }
    qreal textOpacity() const noexcept { return m_textOpacity; }

protected:
    void enterEvent(QEnterEvent *event) override;
    void leaveEvent(QEvent *event) override;
    void paintEvent(QPaintEvent *event) override;

private:
    void setAnimatedWidth(int width);
    void setBackgroundColor(const QColor &color);
    void setPressScale(qreal scale);
    void setIconRotation(qreal degrees);
    void setIconPrimaryColor(const QColor &color);
    void setIconSecondaryColor(const QColor &color);
    void setTextOffset(qreal offset);
    void setTextOpacity(qreal opacity);
    void setHoveredAppearance(bool hovered);
    void animate(QPropertyAnimation *animation, const QVariant &endValue,
                 int duration, const QEasingCurve &easing = QEasingCurve::Linear);

    int m_animatedWidth = 32;
    QColor m_backgroundColor = Qt::transparent;
    qreal m_pressScale = 1.0;
    qreal m_iconRotation = 0.0;
    QColor m_iconPrimaryColor = QColor(QStringLiteral("#FFFFFF"));
    QColor m_iconSecondaryColor = QColor(QStringLiteral("#CFD8DC"));
    qreal m_textOffset = -10.0;
    qreal m_textOpacity = 0.0;
    bool m_hovered = false;

    QPropertyAnimation *m_widthAnimation;
    QPropertyAnimation *m_backgroundAnimation;
    QPropertyAnimation *m_scaleAnimation;
    QPropertyAnimation *m_rotationAnimation;
    QPropertyAnimation *m_primaryColorAnimation;
    QPropertyAnimation *m_secondaryColorAnimation;
    QPropertyAnimation *m_textOffsetAnimation;
    QPropertyAnimation *m_textOpacityAnimation;
};

} // namespace newvisi

#endif // NEWVISI_AIASSISTBUTTON_H
