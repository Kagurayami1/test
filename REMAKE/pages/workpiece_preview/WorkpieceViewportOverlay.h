#ifndef NEWVISI_WORKPIECEVIEWPORTOVERLAY_H
#define NEWVISI_WORKPIECEVIEWPORTOVERLAY_H

#include "rendering/vtk/VtkViewState.h"

#include <QFrame>
#include <QPointF>
#include <QRect>

namespace newvisi {

class WorkpieceViewportOverlay : public QFrame
{
    Q_OBJECT

public:
    explicit WorkpieceViewportOverlay(QWidget *parent = nullptr);

    void setSceneAvailable(bool available);
    void setViewportActive(bool active);
    void setCameraViewState(const VtkCameraViewState &state);
    void setFramesPerSecond(int framesPerSecond);
    void syncGeometry(const QRect &viewportRect);

    bool sceneAvailable() const noexcept { return m_sceneAvailable; }
    bool viewportActive() const noexcept { return m_viewportActive; }
    int framesPerSecond() const noexcept { return m_framesPerSecond; }
    QString framesPerSecondText() const;
    QString hoveredDirectionLabel() const;
    QPointF directionCenter(GeometryViewDirection direction) const;
    QRect directionHitRect(GeometryViewDirection direction) const;
    bool directionVisible(GeometryViewDirection direction) const;
    bool directionConnectsToOrigin(GeometryViewDirection direction) const;

signals:
    void viewDirectionRequested(newvisi::GeometryViewDirection direction);
    void framesPerSecondChanged(int framesPerSecond);

protected:
    void paintEvent(QPaintEvent *event) override;
    void mousePressEvent(QMouseEvent *event) override;
    void mouseReleaseEvent(QMouseEvent *event) override;
    void mouseMoveEvent(QMouseEvent *event) override;
    void leaveEvent(QEvent *event) override;

private:
    GeometryViewDirection directionAt(const QPoint &position, bool *hit) const;
    double cameraDepth(GeometryViewDirection direction) const;
    void refreshVisibility();

    QVector3D m_cameraRight = QVector3D(0.7071F, 0.7071F, 0.0F);
    QVector3D m_cameraUp = QVector3D(-0.4082F, 0.4082F, 0.8165F);
    QVector3D m_cameraBack = QVector3D(0.5774F, -0.5774F, 0.5774F);
    GeometryViewDirection m_pressedDirection = GeometryViewDirection::PositiveX;
    GeometryViewDirection m_hoveredDirection = GeometryViewDirection::PositiveX;
    double m_azimuthDegrees = -45.0;
    double m_elevationDegrees = 35.0;
    int m_framesPerSecond = -1;
    bool m_sceneAvailable = false;
    bool m_viewportActive = false;
    bool m_directionPressed = false;
    bool m_hasHoveredDirection = false;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEVIEWPORTOVERLAY_H
