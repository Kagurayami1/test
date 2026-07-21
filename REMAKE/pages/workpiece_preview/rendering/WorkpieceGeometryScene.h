#ifndef NEWVISI_WORKPIECEGEOMETRYSCENE_H
#define NEWVISI_WORKPIECEGEOMETRYSCENE_H

#include "models/GeometryData.h"

#include <QPointF>
#include <QVector>

#include <memory>

class vtkRenderer;

namespace newvisi {

enum class WorkpieceSceneKind { None, Mesh, PointCloud };
enum class WorkpieceWeldDisplayMode { Hidden, Selected, All };

struct WorkpieceGeometrySceneDiagnostics
{
    WorkpieceSceneKind sceneKind = WorkpieceSceneKind::None;
    WorkpieceWeldDisplayMode weldDisplayMode = WorkpieceWeldDisplayMode::Hidden;
    int geometryActorCount = 0;
    int weldActorCount = 0;
    int trackballActorCount = 0;
    int wireframeActorCount = 0;
    int wireframeLineCount = 0;
    double geometryOpacity = 0.0;
    bool geometryUsesWireframe = false;
    bool selectionUsesSurface = false;
    QVector<int> selectedCellIds;
};

class WorkpieceGeometryScene
{
public:
    explicit WorkpieceGeometryScene(vtkRenderer *renderer);
    ~WorkpieceGeometryScene();

    WorkpieceGeometryScene(const WorkpieceGeometryScene &) = delete;
    WorkpieceGeometryScene &operator=(const WorkpieceGeometryScene &) = delete;

    void setMesh(MeshData mesh);
    void setPointCloud(PointCloudData cloud);
    void clear();

    void setWelds(QVector<WeldSeam> seams);
    bool highlightWeld(int index);
    bool showAllWelds();
    void hideWelds();

    void setTrackballVisible(bool visible);
    void setWireframeMode(bool enabled);
    void setFaceSelectionEnabled(bool enabled);
    void clearFaceSelection();
    void setSelectedCellIds(QVector<int> cellIds);
    int pickGeometryCell(const QPointF &displayPosition) const;
    void restoreGeometryDisplayMode();
    void shutdown();

    WorkpieceSceneKind sceneKind() const noexcept { return m_sceneKind; }
    WorkpieceWeldDisplayMode weldDisplayMode() const noexcept
    {
        return m_weldDisplayMode;
    }
    int weldCount() const noexcept { return m_welds.size(); }
    int highlightedWeldIndex() const noexcept { return m_highlightedWeldIndex; }
    bool trackballVisible() const noexcept { return m_trackballVisible; }
    bool wireframeMode() const noexcept { return m_wireframeMode; }
    bool faceSelectionEnabled() const noexcept { return m_faceSelectionEnabled; }
    const MeshData &meshData() const noexcept { return m_mesh; }
    QVector3D center() const noexcept { return m_sceneCenter; }
    float radius() const noexcept { return m_sceneRadius; }
    double trackballRadius() const noexcept;
    WorkpieceGeometrySceneDiagnostics diagnostics() const noexcept;

    static constexpr int wireframeTargetTriangleCount() noexcept { return 400; }
    static constexpr double wireframeSurfaceOpacity() noexcept { return 0.12; }

private:
    void updateBounds(const QVector3D &minimum, const QVector3D &maximum);
    void replaceGeometryActor();
    void rebuildWeldActors();
    void clearWeldActors();
    void rebuildTrackballActors();
    void clearTrackballActors();
    void rebuildWireframeActor();
    void clearWireframeActor();
    void applyGeometryDisplayMode();
    void clearSelectionActor();
    void rebuildSelectionActor();

    class Private;
    std::unique_ptr<Private> d;
    WorkpieceSceneKind m_sceneKind = WorkpieceSceneKind::None;
    MeshData m_mesh;
    QVector<WeldSeam> m_welds;
    WorkpieceWeldDisplayMode m_weldDisplayMode =
        WorkpieceWeldDisplayMode::Hidden;
    int m_highlightedWeldIndex = -1;
    QVector3D m_sceneCenter;
    float m_sceneRadius = 1.0F;
    QVector<int> m_selectedCellIds;
    bool m_trackballVisible = false;
    bool m_wireframeMode = false;
    bool m_faceSelectionEnabled = true;
    bool m_shutdown = false;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEGEOMETRYSCENE_H
