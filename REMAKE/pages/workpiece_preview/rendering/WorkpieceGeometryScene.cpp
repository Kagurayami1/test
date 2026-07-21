#include "pages/workpiece_preview/rendering/WorkpieceGeometryScene.h"

#include "rendering/vtk/layers/VtkPointCloudLayer.h"

#include <vtkActor.h>
#include <vtkCellArray.h>
#include <vtkCellPicker.h>
#include <vtkCleanPolyData.h>
#include <vtkDecimatePro.h>
#include <vtkExtractEdges.h>
#include <vtkMapper.h>
#include <vtkNew.h>
#include <vtkPoints.h>
#include <vtkPolyData.h>
#include <vtkPolyDataMapper.h>
#include <vtkPolyDataNormals.h>
#include <vtkProperty.h>
#include <vtkRenderer.h>
#include <vtkSmartPointer.h>
#include <vtkSphereSource.h>

#include <array>
#include <cmath>
#include <utility>
#include <vector>

namespace newvisi {
namespace {

vtkSmartPointer<vtkPolyData> meshPolyData(const MeshData &mesh)
{
    vtkNew<vtkPoints> points;
    points->SetDataTypeToFloat();
    points->Allocate(vtkIdType(mesh.triangles.size()) * 3);

    vtkNew<vtkCellArray> polygons;
    std::vector<vtkIdType> polygonCells;
    polygonCells.reserve(size_t(mesh.triangles.size()) * 4);
    for (const Triangle &triangle : mesh.triangles) {
        const vtkIdType ids[3] = {
            points->InsertNextPoint(triangle.a.x(), triangle.a.y(), triangle.a.z()),
            points->InsertNextPoint(triangle.b.x(), triangle.b.y(), triangle.b.z()),
            points->InsertNextPoint(triangle.c.x(), triangle.c.y(), triangle.c.z())
        };
        polygonCells.push_back(3);
        polygonCells.insert(polygonCells.end(), ids, ids + 3);
    }
    polygons->ImportLegacyFormat(polygonCells.data(),
                                 vtkIdType(polygonCells.size()));

    vtkNew<vtkPolyData> source;
    source->SetPoints(points);
    source->SetPolys(polygons);

    vtkNew<vtkCleanPolyData> clean;
    clean->SetInputData(source);
    clean->PointMergingOn();
    clean->ToleranceIsAbsoluteOn();
    clean->SetAbsoluteTolerance(0.0);

    vtkNew<vtkPolyDataNormals> normals;
    normals->SetInputConnection(clean->GetOutputPort());
    normals->ConsistencyOn();
    normals->AutoOrientNormalsOn();
    normals->ComputePointNormalsOn();
    normals->ComputeCellNormalsOff();
    normals->SplittingOn();
    normals->SetFeatureAngle(55.0);
    normals->Update();

    vtkSmartPointer<vtkPolyData> result = vtkSmartPointer<vtkPolyData>::New();
    result->DeepCopy(normals->GetOutput());
    return result;
}

vtkSmartPointer<vtkActor> weldActor(const WeldSeam &seam,
                                    const QColor &color,
                                    double lineWidth)
{
    if (seam.points.size() < 2) return {};

    vtkNew<vtkPoints> points;
    points->SetDataTypeToFloat();
    points->Allocate(seam.points.size());
    std::vector<vtkIdType> ids;
    ids.reserve(size_t(seam.points.size()));
    for (const QVector3D &point : seam.points) {
        ids.push_back(points->InsertNextPoint(point.x(), point.y(), point.z()));
    }

    vtkNew<vtkCellArray> lines;
    std::vector<vtkIdType> lineCells;
    lineCells.reserve(ids.size() + 1);
    lineCells.push_back(vtkIdType(ids.size()));
    lineCells.insert(lineCells.end(), ids.begin(), ids.end());
    lines->ImportLegacyFormat(lineCells.data(), vtkIdType(lineCells.size()));
    vtkNew<vtkPolyData> polyData;
    polyData->SetPoints(points);
    polyData->SetLines(lines);

    vtkNew<vtkPolyDataMapper> mapper;
    mapper->SetInputData(polyData);
    mapper->SetResolveCoincidentTopologyToPolygonOffset();
    mapper->SetRelativeCoincidentTopologyLineOffsetParameters(-1.0, -1.0);

    vtkSmartPointer<vtkActor> actor = vtkSmartPointer<vtkActor>::New();
    actor->SetMapper(mapper);
    actor->GetProperty()->SetColor(color.redF(), color.greenF(), color.blueF());
    actor->GetProperty()->SetLineWidth(float(lineWidth));
    actor->GetProperty()->SetRenderLinesAsTubes(true);
    actor->GetProperty()->LightingOff();
    actor->SetPickable(false);
    return actor;
}

vtkSmartPointer<vtkActor> trackballRingActor(const QVector3D &center,
                                             double radius,
                                             int normalAxis,
                                             const QColor &color)
{
    constexpr int segmentCount = 128;
    constexpr double pi = 3.14159265358979323846;
    vtkNew<vtkPoints> points;
    points->SetDataTypeToFloat();
    points->Allocate(segmentCount);
    for (int segment = 0; segment < segmentCount; ++segment) {
        const double angle = 2.0 * pi * double(segment) / double(segmentCount);
        QVector3D point = center;
        const float first = float(radius * std::cos(angle));
        const float second = float(radius * std::sin(angle));
        if (normalAxis == 0) point += QVector3D(0.0F, first, second);
        else if (normalAxis == 1) point += QVector3D(first, 0.0F, second);
        else point += QVector3D(first, second, 0.0F);
        points->InsertNextPoint(point.x(), point.y(), point.z());
    }

    std::vector<vtkIdType> lineCells;
    lineCells.reserve(segmentCount + 2);
    lineCells.push_back(segmentCount + 1);
    for (int segment = 0; segment < segmentCount; ++segment) {
        lineCells.push_back(segment);
    }
    lineCells.push_back(0);
    vtkNew<vtkCellArray> lines;
    lines->ImportLegacyFormat(lineCells.data(), vtkIdType(lineCells.size()));
    vtkNew<vtkPolyData> polyData;
    polyData->SetPoints(points);
    polyData->SetLines(lines);
    vtkNew<vtkPolyDataMapper> mapper;
    mapper->SetInputData(polyData);

    vtkSmartPointer<vtkActor> actor = vtkSmartPointer<vtkActor>::New();
    actor->SetMapper(mapper);
    actor->SetPickable(false);
    actor->GetProperty()->SetColor(color.redF(), color.greenF(), color.blueF());
    actor->GetProperty()->SetOpacity(0.46);
    actor->GetProperty()->SetLineWidth(1.8F);
    actor->GetProperty()->SetRenderLinesAsTubes(true);
    actor->GetProperty()->LightingOff();
    return actor;
}

} // namespace

class WorkpieceGeometryScene::Private
{
public:
    vtkRenderer *renderer = nullptr;
    vtkSmartPointer<vtkActor> geometryActor;
    vtkSmartPointer<vtkPolyData> geometryData;
    vtkSmartPointer<vtkActor> wireframeActor;
    vtkSmartPointer<vtkPolyData> wireframeData;
    vtkSmartPointer<vtkActor> selectionActor;
    vtkSmartPointer<vtkCellPicker> cellPicker;
    std::vector<vtkSmartPointer<vtkActor>> weldActors;
    std::vector<vtkSmartPointer<vtkActor>> trackballActors;
    VtkPointCloudLayer pointCloudLayer;
};

WorkpieceGeometryScene::WorkpieceGeometryScene(vtkRenderer *renderer)
    : d(std::make_unique<Private>())
{
    d->renderer = renderer;
    d->cellPicker = vtkSmartPointer<vtkCellPicker>::New();
    d->cellPicker->SetTolerance(0.0005);
    d->pointCloudLayer.attach(renderer);
}

WorkpieceGeometryScene::~WorkpieceGeometryScene()
{
    shutdown();
}

void WorkpieceGeometryScene::setMesh(MeshData mesh)
{
    clearFaceSelection();
    m_mesh = std::move(mesh);
    m_sceneKind = WorkpieceSceneKind::Mesh;
    m_weldDisplayMode = WorkpieceWeldDisplayMode::Hidden;
    m_highlightedWeldIndex = -1;
    clearWeldActors();
    updateBounds(m_mesh.boundsMin, m_mesh.boundsMax);
    replaceGeometryActor();
}

void WorkpieceGeometryScene::setPointCloud(PointCloudData cloud)
{
    clearFaceSelection();
    m_mesh = {};
    m_sceneKind = WorkpieceSceneKind::PointCloud;
    m_weldDisplayMode = WorkpieceWeldDisplayMode::Hidden;
    m_highlightedWeldIndex = -1;
    clearWeldActors();
    d->pointCloudLayer.setData(cloud);
    const VtkPointCloudLayerDiagnostics pointCloud =
        d->pointCloudLayer.diagnostics();
    updateBounds(pointCloud.boundsMinimum, pointCloud.boundsMaximum);
    replaceGeometryActor();
}

void WorkpieceGeometryScene::clear()
{
    clearFaceSelection();
    clearTrackballActors();
    clearWireframeActor();
    if (d->renderer && d->geometryActor) {
        d->renderer->RemoveActor(d->geometryActor);
    }
    d->geometryActor = nullptr;
    d->geometryData = nullptr;
    d->pointCloudLayer.clear();
    clearWeldActors();
    m_mesh = {};
    m_welds.clear();
    m_sceneKind = WorkpieceSceneKind::None;
    m_weldDisplayMode = WorkpieceWeldDisplayMode::Hidden;
    m_highlightedWeldIndex = -1;
    m_sceneCenter = {};
    m_sceneRadius = 1.0F;
}

void WorkpieceGeometryScene::setWelds(QVector<WeldSeam> seams)
{
    m_welds = std::move(seams);
    m_weldDisplayMode = WorkpieceWeldDisplayMode::Hidden;
    m_highlightedWeldIndex = -1;
    clearWeldActors();
}

bool WorkpieceGeometryScene::highlightWeld(int index)
{
    if (index < 0 || index >= m_welds.size()) return false;
    m_highlightedWeldIndex = index;
    m_weldDisplayMode = WorkpieceWeldDisplayMode::Selected;
    rebuildWeldActors();
    return true;
}

bool WorkpieceGeometryScene::showAllWelds()
{
    if (m_welds.isEmpty()) return false;
    m_highlightedWeldIndex = -1;
    m_weldDisplayMode = WorkpieceWeldDisplayMode::All;
    rebuildWeldActors();
    return true;
}

void WorkpieceGeometryScene::hideWelds()
{
    m_highlightedWeldIndex = -1;
    m_weldDisplayMode = WorkpieceWeldDisplayMode::Hidden;
    clearWeldActors();
}

void WorkpieceGeometryScene::setTrackballVisible(bool visible)
{
    if (m_trackballVisible == visible) return;
    m_trackballVisible = visible;
    if (visible) rebuildTrackballActors();
    else clearTrackballActors();
}

void WorkpieceGeometryScene::setWireframeMode(bool enabled)
{
    if (m_wireframeMode == enabled) return;
    m_wireframeMode = enabled;
    applyGeometryDisplayMode();
}

void WorkpieceGeometryScene::setFaceSelectionEnabled(bool enabled)
{
    if (m_faceSelectionEnabled == enabled) return;
    m_faceSelectionEnabled = enabled;
    if (!enabled) clearFaceSelection();
}

void WorkpieceGeometryScene::clearFaceSelection()
{
    m_selectedCellIds.clear();
    clearSelectionActor();
}

void WorkpieceGeometryScene::setSelectedCellIds(QVector<int> cellIds)
{
    m_selectedCellIds = std::move(cellIds);
    rebuildSelectionActor();
}

int WorkpieceGeometryScene::pickGeometryCell(const QPointF &displayPosition) const
{
    if (!d->renderer || !d->geometryActor || !d->cellPicker
        || m_sceneKind != WorkpieceSceneKind::Mesh) {
        return -1;
    }
    d->cellPicker->InitializePickList();
    d->cellPicker->AddPickList(d->geometryActor);
    d->cellPicker->PickFromListOn();
    const int picked = d->cellPicker->Pick(displayPosition.x(),
                                           displayPosition.y(),
                                           0.0, d->renderer);
    if (!picked || d->cellPicker->GetActor() != d->geometryActor) return -1;
    const vtkIdType pickedCell = d->cellPicker->GetCellId();
    return pickedCell < 0 ? -1 : int(pickedCell);
}

void WorkpieceGeometryScene::restoreGeometryDisplayMode()
{
    applyGeometryDisplayMode();
}

void WorkpieceGeometryScene::shutdown()
{
    if (m_shutdown) return;
    m_shutdown = true;
    clear();
    d->pointCloudLayer.detach();
    d->renderer = nullptr;
}

double WorkpieceGeometryScene::trackballRadius() const noexcept
{
    return double(m_sceneRadius) * 1.16;
}

WorkpieceGeometrySceneDiagnostics
WorkpieceGeometryScene::diagnostics() const noexcept
{
    WorkpieceGeometrySceneDiagnostics result;
    result.sceneKind = m_sceneKind;
    result.weldDisplayMode = m_weldDisplayMode;
    result.geometryActorCount = d->geometryActor ? 1 : 0;
    result.geometryActorCount += d->pointCloudLayer.diagnostics().actorCount;
    result.weldActorCount = int(d->weldActors.size());
    result.trackballActorCount = int(d->trackballActors.size());
    result.wireframeActorCount = d->wireframeActor ? 1 : 0;
    result.wireframeLineCount = d->wireframeData
        ? int(d->wireframeData->GetNumberOfLines()) : 0;
    result.geometryOpacity = d->geometryActor
        ? d->geometryActor->GetProperty()->GetOpacity() : 0.0;
    result.geometryUsesWireframe = d->geometryActor && m_wireframeMode
        && d->wireframeActor && d->wireframeActor->GetVisibility()
        && d->geometryActor->GetVisibility()
        && std::abs(result.geometryOpacity - wireframeSurfaceOpacity()) < 1.0e-6;
    result.selectionUsesSurface = d->selectionActor
        && d->selectionActor->GetProperty()->GetRepresentation() == VTK_SURFACE;
    result.selectedCellIds = m_selectedCellIds;
    return result;
}

void WorkpieceGeometryScene::updateBounds(const QVector3D &minimum,
                                          const QVector3D &maximum)
{
    m_sceneCenter = (minimum + maximum) * 0.5F;
    m_sceneRadius = qMax(1.0e-5F, (maximum - minimum).length() * 0.5F);
}

void WorkpieceGeometryScene::replaceGeometryActor()
{
    clearWireframeActor();
    if (d->renderer && d->geometryActor) d->renderer->RemoveActor(d->geometryActor);
    d->geometryActor = nullptr;
    d->geometryData = nullptr;

    if (m_sceneKind == WorkpieceSceneKind::PointCloud) {
        if (m_trackballVisible) rebuildTrackballActors();
        return;
    }
    d->pointCloudLayer.clear();
    if (m_sceneKind != WorkpieceSceneKind::Mesh || !d->renderer) return;

    d->geometryData = meshPolyData(m_mesh);
    vtkNew<vtkPolyDataMapper> mapper;
    mapper->SetInputData(d->geometryData);
    mapper->ScalarVisibilityOff();
    d->geometryActor = vtkSmartPointer<vtkActor>::New();
    d->geometryActor->SetMapper(mapper);
    d->geometryActor->SetPickable(true);
    d->geometryActor->GetProperty()->SetColor(0.561, 0.659, 0.737);
    d->geometryActor->GetProperty()->SetOpacity(1.0);
    d->geometryActor->GetProperty()->SetInterpolationToPhong();
    d->geometryActor->GetProperty()->SetAmbient(0.28);
    d->geometryActor->GetProperty()->SetDiffuse(0.72);
    d->geometryActor->GetProperty()->SetSpecular(0.12);
    d->geometryActor->GetProperty()->SetSpecularPower(18.0);
    d->geometryActor->GetProperty()->EdgeVisibilityOff();
    d->renderer->AddActor(d->geometryActor);
    applyGeometryDisplayMode();
    if (m_trackballVisible) rebuildTrackballActors();
}

void WorkpieceGeometryScene::rebuildWeldActors()
{
    clearWeldActors();
    if (!d->renderer) return;
    const auto appendActor = [this](const WeldSeam &seam,
                                    const QColor &color,
                                    double lineWidth) {
        vtkSmartPointer<vtkActor> actor = weldActor(seam, color, lineWidth);
        if (!actor) return;
        d->renderer->AddActor(actor);
        d->weldActors.push_back(std::move(actor));
    };
    if (m_weldDisplayMode == WorkpieceWeldDisplayMode::Selected
        && m_highlightedWeldIndex >= 0
        && m_highlightedWeldIndex < m_welds.size()) {
        appendActor(m_welds.at(m_highlightedWeldIndex),
                    QColor(QStringLiteral("#ff4d6d")), 12.0);
    } else if (m_weldDisplayMode == WorkpieceWeldDisplayMode::All) {
        for (const WeldSeam &seam : std::as_const(m_welds)) {
            appendActor(seam, QColor(QStringLiteral("#ffcc00")), 10.0);
        }
    }
}

void WorkpieceGeometryScene::clearWeldActors()
{
    if (d->renderer) {
        for (const vtkSmartPointer<vtkActor> &actor : d->weldActors) {
            d->renderer->RemoveActor(actor);
        }
    }
    d->weldActors.clear();
}

void WorkpieceGeometryScene::rebuildTrackballActors()
{
    clearTrackballActors();
    if (!d->renderer || !m_trackballVisible
        || m_sceneKind == WorkpieceSceneKind::None) return;

    const double ringRadius = trackballRadius();
    vtkNew<vtkSphereSource> sphere;
    sphere->SetCenter(m_sceneCenter.x(), m_sceneCenter.y(), m_sceneCenter.z());
    sphere->SetRadius(ringRadius);
    sphere->SetThetaResolution(48);
    sphere->SetPhiResolution(24);
    vtkNew<vtkPolyDataMapper> sphereMapper;
    sphereMapper->SetInputConnection(sphere->GetOutputPort());
    vtkSmartPointer<vtkActor> sphereActor = vtkSmartPointer<vtkActor>::New();
    sphereActor->SetMapper(sphereMapper);
    sphereActor->SetPickable(false);
    sphereActor->GetProperty()->SetRepresentationToSurface();
    sphereActor->GetProperty()->SetColor(0.36, 0.62, 0.73);
    sphereActor->GetProperty()->SetOpacity(0.055);
    sphereActor->GetProperty()->LightingOff();
    d->renderer->AddActor(sphereActor);
    d->trackballActors.push_back(std::move(sphereActor));

    const std::array<QColor, 3> colors = {
        QColor(QStringLiteral("#ef4056")),
        QColor(QStringLiteral("#80c41c")),
        QColor(QStringLiteral("#2f8ee5"))
    };
    for (int axis = 0; axis < 3; ++axis) {
        vtkSmartPointer<vtkActor> ring = trackballRingActor(
            m_sceneCenter, ringRadius * 1.005, axis, colors.at(size_t(axis)));
        d->renderer->AddActor(ring);
        d->trackballActors.push_back(std::move(ring));
    }
}

void WorkpieceGeometryScene::clearTrackballActors()
{
    if (d->renderer) {
        for (const vtkSmartPointer<vtkActor> &actor : d->trackballActors) {
            d->renderer->RemoveActor(actor);
        }
    }
    d->trackballActors.clear();
}

void WorkpieceGeometryScene::rebuildWireframeActor()
{
    clearWireframeActor();
    if (!d->renderer || !d->geometryData
        || m_sceneKind != WorkpieceSceneKind::Mesh || !m_wireframeMode) return;

    vtkSmartPointer<vtkPolyData> wireSource = d->geometryData;
    const vtkIdType inputTriangles = d->geometryData->GetNumberOfPolys();
    if (inputTriangles > wireframeTargetTriangleCount()) {
        const double requestedReduction = 1.0
            - double(wireframeTargetTriangleCount()) / double(inputTriangles);
        vtkNew<vtkDecimatePro> decimate;
        decimate->SetInputData(d->geometryData);
        decimate->SetTargetReduction(qBound(0.0, requestedReduction, 0.995));
        decimate->PreserveTopologyOn();
        decimate->SplittingOff();
        decimate->BoundaryVertexDeletionOn();
        decimate->AccumulateErrorOn();
        decimate->Update();
        wireSource = vtkSmartPointer<vtkPolyData>::New();
        wireSource->DeepCopy(decimate->GetOutput());
    }

    vtkNew<vtkExtractEdges> edges;
    edges->SetInputData(wireSource);
    edges->UseAllPointsOn();
    edges->Update();
    d->wireframeData = vtkSmartPointer<vtkPolyData>::New();
    d->wireframeData->DeepCopy(edges->GetOutput());

    vtkNew<vtkPolyDataMapper> mapper;
    mapper->SetInputData(d->wireframeData);
    d->wireframeActor = vtkSmartPointer<vtkActor>::New();
    d->wireframeActor->SetMapper(mapper);
    d->wireframeActor->SetPickable(false);
    d->wireframeActor->GetProperty()->SetColor(0.70, 0.82, 0.90);
    d->wireframeActor->GetProperty()->SetOpacity(0.82);
    d->wireframeActor->GetProperty()->SetLineWidth(0.85F);
    d->wireframeActor->GetProperty()->SetRenderLinesAsTubes(false);
    d->wireframeActor->GetProperty()->LightingOff();
    d->renderer->AddActor(d->wireframeActor);
}

void WorkpieceGeometryScene::clearWireframeActor()
{
    if (d->renderer && d->wireframeActor) d->renderer->RemoveActor(d->wireframeActor);
    d->wireframeActor = nullptr;
    d->wireframeData = nullptr;
}

void WorkpieceGeometryScene::applyGeometryDisplayMode()
{
    if (!d->geometryActor) return;
    vtkProperty *property = d->geometryActor->GetProperty();
    if (m_sceneKind == WorkpieceSceneKind::Mesh && m_wireframeMode) {
        property->SetRepresentationToSurface();
        property->SetOpacity(wireframeSurfaceOpacity());
        property->LightingOn();
        property->SetInterpolationToPhong();
        property->SetAmbient(0.48);
        property->SetDiffuse(0.52);
        property->SetSpecular(0.0);
        d->geometryActor->VisibilityOn();
        if (!d->wireframeActor) rebuildWireframeActor();
        if (d->wireframeActor) d->wireframeActor->VisibilityOn();
    } else if (m_sceneKind == WorkpieceSceneKind::Mesh) {
        clearWireframeActor();
        d->geometryActor->VisibilityOn();
        property->SetRepresentationToSurface();
        property->SetOpacity(1.0);
        property->LightingOn();
        property->SetInterpolationToPhong();
        property->SetAmbient(0.28);
        property->SetDiffuse(0.72);
        property->SetSpecular(0.12);
        property->SetSpecularPower(18.0);
    } else {
        clearWireframeActor();
        d->geometryActor->VisibilityOn();
        property->SetOpacity(1.0);
    }
    if (d->selectionActor) {
        d->selectionActor->GetProperty()->SetRepresentationToSurface();
    }
}

void WorkpieceGeometryScene::clearSelectionActor()
{
    if (d->renderer && d->selectionActor) d->renderer->RemoveActor(d->selectionActor);
    d->selectionActor = nullptr;
}

void WorkpieceGeometryScene::rebuildSelectionActor()
{
    clearSelectionActor();
    if (!d->renderer || m_selectedCellIds.isEmpty()
        || m_sceneKind != WorkpieceSceneKind::Mesh) return;

    MeshData selectedMesh;
    selectedMesh.boundsMin = m_mesh.boundsMin;
    selectedMesh.boundsMax = m_mesh.boundsMax;
    selectedMesh.unit = m_mesh.unit;
    selectedMesh.triangles.reserve(m_selectedCellIds.size());
    for (int cellId : std::as_const(m_selectedCellIds)) {
        if (cellId >= 0 && cellId < m_mesh.triangles.size()) {
            selectedMesh.triangles.push_back(m_mesh.triangles.at(cellId));
        }
    }
    if (selectedMesh.triangles.isEmpty()) return;

    vtkNew<vtkPolyDataMapper> mapper;
    mapper->SetInputData(meshPolyData(selectedMesh));
    mapper->SetResolveCoincidentTopologyToPolygonOffset();
    mapper->SetRelativeCoincidentTopologyPolygonOffsetParameters(-2.0, -2.0);
    d->selectionActor = vtkSmartPointer<vtkActor>::New();
    d->selectionActor->SetMapper(mapper);
    d->selectionActor->SetPickable(false);
    d->selectionActor->GetProperty()->SetRepresentationToSurface();
    d->selectionActor->GetProperty()->SetColor(1.0, 0.36, 0.12);
    d->selectionActor->GetProperty()->SetOpacity(0.88);
    d->selectionActor->GetProperty()->SetAmbient(0.75);
    d->selectionActor->GetProperty()->SetDiffuse(0.25);
    d->selectionActor->GetProperty()->SetSpecular(0.0);
    d->renderer->AddActor(d->selectionActor);
}

} // namespace newvisi
