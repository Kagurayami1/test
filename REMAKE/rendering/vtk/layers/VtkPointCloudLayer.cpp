#include "rendering/vtk/layers/VtkPointCloudLayer.h"

#include <QThread>

#include <vtkActor.h>
#include <vtkCellArray.h>
#include <vtkDataArray.h>
#include <vtkNew.h>
#include <vtkPointData.h>
#include <vtkPoints.h>
#include <vtkPolyData.h>
#include <vtkPolyDataMapper.h>
#include <vtkProperty.h>
#include <vtkRenderer.h>
#include <vtkSmartPointer.h>
#include <vtkUnsignedCharArray.h>

#include <vector>

namespace newvisi {

class VtkPointCloudLayer::Private
{
public:
    void assertOwnerThread() const
    {
        Q_ASSERT(ownerThread == QThread::currentThread());
    }

    QThread *ownerThread = QThread::currentThread();
    vtkRenderer *renderer = nullptr;
    vtkSmartPointer<vtkPolyData> polyData;
    vtkSmartPointer<vtkPolyDataMapper> mapper;
    vtkSmartPointer<vtkActor> actor;
    VtkPointCloudLayerDiagnostics diagnostics;
};

VtkPointCloudLayer::VtkPointCloudLayer()
    : d(std::make_unique<Private>())
{
}

VtkPointCloudLayer::~VtkPointCloudLayer()
{
    detach();
    clear();
}

bool VtkPointCloudLayer::setData(const PointCloudData &cloud)
{
    d->assertOwnerThread();
    if (cloud.points.isEmpty()) return false;

    const bool wasAttached = d->renderer && d->actor;
    if (wasAttached) d->renderer->RemoveActor(d->actor);

    vtkNew<vtkPoints> points;
    points->SetDataTypeToFloat();
    points->Allocate(cloud.points.size());

    vtkNew<vtkCellArray> vertices;
    std::vector<vtkIdType> vertexCells;
    vertexCells.reserve(size_t(cloud.points.size()) * 2);
    QVector3D minimum = cloud.points.first();
    QVector3D maximum = minimum;
    for (const QVector3D &point : cloud.points) {
        const vtkIdType id = points->InsertNextPoint(
            point.x(), point.y(), point.z());
        vertexCells.push_back(1);
        vertexCells.push_back(id);
        minimum.setX(qMin(minimum.x(), point.x()));
        minimum.setY(qMin(minimum.y(), point.y()));
        minimum.setZ(qMin(minimum.z(), point.z()));
        maximum.setX(qMax(maximum.x(), point.x()));
        maximum.setY(qMax(maximum.y(), point.y()));
        maximum.setZ(qMax(maximum.z(), point.z()));
    }
    vertices->ImportLegacyFormat(vertexCells.data(),
                                 vtkIdType(vertexCells.size()));

    d->polyData = vtkSmartPointer<vtkPolyData>::New();
    d->polyData->SetPoints(points);
    d->polyData->SetVerts(vertices);
    if (cloud.hasColors()) {
        vtkNew<vtkUnsignedCharArray> colors;
        colors->SetName("rgb");
        colors->SetNumberOfComponents(3);
        colors->Allocate(cloud.colors.size() * 3);
        vtkDataArray *colorData = colors;
        for (vtkIdType index = 0; index < cloud.colors.size(); ++index) {
            const QColor &color = cloud.colors.at(int(index));
            colorData->InsertNextTuple3(color.red(), color.green(), color.blue());
        }
        d->polyData->GetPointData()->SetScalars(colors);
    }

    d->mapper = vtkSmartPointer<vtkPolyDataMapper>::New();
    d->mapper->SetInputData(d->polyData);
    if (cloud.hasColors()) {
        d->mapper->SetScalarModeToUsePointData();
        d->mapper->SetColorModeToDirectScalars();
        d->mapper->ScalarVisibilityOn();
    } else {
        d->mapper->ScalarVisibilityOff();
    }

    d->actor = vtkSmartPointer<vtkActor>::New();
    d->actor->SetMapper(d->mapper);
    d->actor->SetPickable(true);
    if (!cloud.hasColors()) {
        d->actor->GetProperty()->SetColor(0.286, 0.714, 1.0);
    }
    d->actor->GetProperty()->SetPointSize(2.0F);
    d->actor->GetProperty()->SetRenderPointsAsSpheres(false);
    d->actor->GetProperty()->LightingOff();

    d->diagnostics.pointCount = cloud.points.size();
    d->diagnostics.actorCount = 1;
    d->diagnostics.hasColors = cloud.hasColors();
    d->diagnostics.pointSize = 2.0;
    d->diagnostics.boundsMinimum = minimum;
    d->diagnostics.boundsMaximum = maximum;
    d->diagnostics.attached = d->renderer != nullptr;
    if (d->renderer) d->renderer->AddActor(d->actor);
    return true;
}

void VtkPointCloudLayer::clear()
{
    d->assertOwnerThread();
    if (d->renderer && d->actor) d->renderer->RemoveActor(d->actor);
    d->actor = nullptr;
    d->mapper = nullptr;
    d->polyData = nullptr;
    d->diagnostics = {};
}

void VtkPointCloudLayer::attach(vtkRenderer *renderer)
{
    d->assertOwnerThread();
    if (d->renderer == renderer) return;
    if (d->renderer && d->actor) d->renderer->RemoveActor(d->actor);
    d->renderer = renderer;
    if (d->renderer && d->actor) d->renderer->AddActor(d->actor);
    d->diagnostics.attached = d->renderer != nullptr;
}

void VtkPointCloudLayer::detach()
{
    d->assertOwnerThread();
    if (d->renderer && d->actor) d->renderer->RemoveActor(d->actor);
    d->renderer = nullptr;
    d->diagnostics.attached = false;
}

VtkPointCloudLayerDiagnostics VtkPointCloudLayer::diagnostics() const noexcept
{
    d->assertOwnerThread();
    return d->diagnostics;
}

} // namespace newvisi
