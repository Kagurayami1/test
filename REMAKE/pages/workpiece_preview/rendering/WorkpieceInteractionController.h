#ifndef NEWVISI_WORKPIECEINTERACTIONCONTROLLER_H
#define NEWVISI_WORKPIECEINTERACTIONCONTROLLER_H

#include "rendering/vtk/VtkViewState.h"

#include <QPoint>
#include <QPointF>
#include <QString>
#include <QVector3D>

class vtkRenderer;

namespace newvisi {

class WorkpieceGeometryScene;

enum class WorkpieceInteractionKey
{
    PitchUp,
    PitchDown,
    YawLeft,
    YawRight,
    RollLeft,
    RollRight,
    Reset,
    PanLeft,
    PanRight,
    PanUp,
    PanDown
};

enum class WorkpiecePointerButton { None, Left, Middle, Right };

struct WorkpieceInteractionState
{
    double azimuthDegrees = -45.0;
    double elevationDegrees = 35.0;
    double rollDegrees = 0.0;
    double zoomFactor = 1.0;
    QPointF panOffset;
    QVector3D cameraPosition;
    QVector3D cameraFocalPoint;
    QVector3D cameraViewUp;
    VtkCameraViewState cameraViewState;
};

struct WorkpieceInteractionResult
{
    bool handled = false;
    bool renderRequested = false;
    bool cameraChanged = false;
    bool contextMenuRequested = false;
    bool selectionChanged = false;
    int selectionSeedCellId = -1;
    int selectedCellCount = 0;
    QString selectionMessage;
};

class WorkpieceInteractionController
{
public:
    WorkpieceInteractionController(vtkRenderer *renderer,
                                   WorkpieceGeometryScene *scene);

    WorkpieceInteractionResult resetCamera();
    WorkpieceInteractionResult setPresetView(GeometryViewDirection direction);
    WorkpieceInteractionResult handleKey(WorkpieceInteractionKey key,
                                         int viewportHeight);
    WorkpieceInteractionResult pointerPress(WorkpiecePointerButton button,
                                            bool shiftModifier,
                                            const QPoint &position,
                                            const QPointF &displayPosition);
    WorkpieceInteractionResult pointerMove(const QPoint &position,
                                           int viewportHeight,
                                           int dragDistance);
    WorkpieceInteractionResult pointerRelease(WorkpiecePointerButton button,
                                              const QPoint &position,
                                              const QPointF &displayPosition,
                                              int dragDistance);
    WorkpieceInteractionResult wheel(double steps);
    WorkpieceInteractionState state() const;
    void shutdown();

    static double worldUnitsPerScreenStep(double parallelScale,
                                          int viewportHeight,
                                          int pixelStep = 16) noexcept;

private:
    enum class DragMode { None, Rotate, Pan, Zoom };

    void translateCameraByScreenPixels(double horizontalPixels,
                                       double verticalPixels,
                                       int viewportHeight);
    int pickCell(const QPointF &displayPosition) const;

    vtkRenderer *m_renderer = nullptr;
    WorkpieceGeometryScene *m_scene = nullptr;
    double m_azimuthDegrees = -45.0;
    double m_elevationDegrees = 35.0;
    double m_rollDegrees = 0.0;
    double m_zoomFactor = 1.0;
    QPointF m_panOffset;
    DragMode m_dragMode = DragMode::None;
    QPoint m_mousePressPosition;
    QPoint m_lastMousePosition;
    bool m_dragExceededThreshold = false;
    bool m_contextMenuCandidate = false;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEINTERACTIONCONTROLLER_H
