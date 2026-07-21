#ifndef NEWVISI_WORKPIECE_GEOMETRYVIEWPORT_H
#define NEWVISI_WORKPIECE_GEOMETRYVIEWPORT_H

#include "models/GeometryData.h"
#include "models/OperationResult.h"
#include "pages/workpiece_preview/rendering/WorkpieceGeometryScene.h"
#include "pages/workpiece_preview/rendering/WorkpieceInteractionController.h"
#include "rendering/vtk/VtkViewState.h"
#include "rendering/vtk/VtkViewportBase.h"

#include <QPoint>

#include <memory>

class QKeyEvent;

namespace newvisi {

class GeometryViewport : public VtkViewportBase
{
    Q_OBJECT

public:
    enum class SceneKind { None, Mesh, PointCloud };
    Q_ENUM(SceneKind)
    enum class WeldDisplayMode { Hidden, Selected, All };
    Q_ENUM(WeldDisplayMode)

    explicit GeometryViewport(QWidget *parent = nullptr);
    ~GeometryViewport() override;

    OperationResult setMesh(MeshData mesh);
    OperationResult setPointCloud(PointCloudData cloud);
    void clearScene();

    void setWelds(QVector<WeldSeam> seams);
    OperationResult highlightWeld(int index);
    OperationResult showAllWelds();
    void hideWelds();

    void resetCamera();
    void setPresetView(GeometryViewDirection direction);
    void setTrackballVisible(bool visible);
    void setWireframeMode(bool enabled);
    void setFaceSelectionEnabled(bool enabled);
    void clearFaceSelection();
    void shutdown() override;

    SceneKind sceneKind() const noexcept;
    int weldCount() const noexcept;
    int highlightedWeldIndex() const noexcept;
    WeldDisplayMode weldDisplayMode() const noexcept;
    quint64 sceneRevision() const noexcept { return m_sceneRevision; }
    WorkpieceGeometrySceneDiagnostics sceneDiagnostics() const noexcept;
    WorkpieceInteractionState interactionState() const;
    double azimuthDegrees() const noexcept;
    double elevationDegrees() const noexcept;
    double zoomFactor() const noexcept;
    QPointF panOffset() const noexcept;
    double rollDegrees() const noexcept;
    bool trackballVisible() const noexcept;
    bool wireframeMode() const noexcept;
    bool faceSelectionEnabled() const noexcept;
    QVector3D trackballCenter() const noexcept;
    double trackballRadius() const noexcept;
    int selectedFaceCount() const noexcept;
    QVector<int> selectedFaceIds() const;
    QVector3D cameraPosition() const;
    QVector3D cameraFocalPoint() const;
    QVector3D cameraViewUp() const;
    VtkCameraViewState cameraViewState() const;

    static double worldUnitsPerScreenStep(double parallelScale,
                                          int viewportHeight,
                                          int pixelStep = 16) noexcept;
    static constexpr int wireframeTargetTriangleCount() noexcept
    {
        return WorkpieceGeometryScene::wireframeTargetTriangleCount();
    }
    static constexpr double wireframeSurfaceOpacity() noexcept
    {
        return WorkpieceGeometryScene::wireframeSurfaceOpacity();
    }

signals:
    void sceneChanged(newvisi::GeometryViewport::SceneKind kind, quint64 revision);
    void cameraChanged(double azimuthDegrees, double elevationDegrees,
                       double zoomFactor, QPointF panOffset);
    void faceSelectionChanged(int seedCellId, int selectedCellCount,
                              QString message);
    void trackballVisibilityChanged(bool visible);
    void wireframeModeChanged(bool enabled);
    void faceSelectionEnabledChanged(bool enabled);
    void contextMenuRequested(QPoint globalPosition);
    void presetViewChanged(newvisi::GeometryViewDirection direction);
    void cameraViewStateChanged(newvisi::VtkCameraViewState state);

protected:
    void keyPressEvent(QKeyEvent *event) override;
    void mousePressEvent(QMouseEvent *event) override;
    void mouseReleaseEvent(QMouseEvent *event) override;
    void mouseMoveEvent(QMouseEvent *event) override;
    void wheelEvent(QWheelEvent *event) override;

private:
    QPointF displayPosition(const QPoint &position) const;
    void applyInteractionResult(const WorkpieceInteractionResult &result,
                                const QPoint &contextPosition = {});
    void publishCamera();

    std::unique_ptr<WorkpieceGeometryScene> m_scene;
    std::unique_ptr<WorkpieceInteractionController> m_interaction;
    quint64 m_sceneRevision = 0;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECE_GEOMETRYVIEWPORT_H
