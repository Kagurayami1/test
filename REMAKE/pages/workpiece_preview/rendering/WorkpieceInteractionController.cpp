#include "pages/workpiece_preview/rendering/WorkpieceInteractionController.h"

#include "pages/workpiece_preview/rendering/ContinuousSurfaceSelector.h"
#include "pages/workpiece_preview/rendering/WorkpieceGeometryScene.h"

#include <vtkCamera.h>
#include <vtkMath.h>
#include <vtkRenderer.h>

#include <cmath>
#include <utility>

namespace newvisi {

WorkpieceInteractionController::WorkpieceInteractionController(
    vtkRenderer *renderer, WorkpieceGeometryScene *scene)
    : m_renderer(renderer)
    , m_scene(scene)
{
}

WorkpieceInteractionResult WorkpieceInteractionController::resetCamera()
{
    WorkpieceInteractionResult result;
    if (!m_renderer || !m_scene) return result;
    vtkCamera *camera = m_renderer->GetActiveCamera();
    const QVector3D center = m_scene->center();
    const double radius = qMax(1.0e-5F, m_scene->radius());
    camera->SetFocalPoint(center.x(), center.y(), center.z());
    camera->SetPosition(center.x() + radius * 1.8,
                        center.y() - radius * 1.8,
                        center.z() + radius * 1.35);
    camera->SetViewUp(0.0, 0.0, 1.0);
    camera->ParallelProjectionOn();
    m_renderer->ResetCamera();
    m_renderer->ResetCameraClippingRange();

    m_azimuthDegrees = -45.0;
    m_elevationDegrees = 35.0;
    m_rollDegrees = 0.0;
    m_zoomFactor = 1.0;
    m_panOffset = {};
    result.handled = true;
    result.cameraChanged = true;
    result.renderRequested = true;
    return result;
}

WorkpieceInteractionResult WorkpieceInteractionController::setPresetView(
    GeometryViewDirection direction)
{
    WorkpieceInteractionResult result;
    if (!m_renderer || !m_scene
        || m_scene->sceneKind() == WorkpieceSceneKind::None) return result;

    QVector3D cameraAxis;
    QVector3D viewUp(0.0F, 0.0F, 1.0F);
    switch (direction) {
    case GeometryViewDirection::PositiveX:
        cameraAxis = QVector3D(1.0F, 0.0F, 0.0F);
        m_azimuthDegrees = 0.0;
        m_elevationDegrees = 0.0;
        break;
    case GeometryViewDirection::NegativeX:
        cameraAxis = QVector3D(-1.0F, 0.0F, 0.0F);
        m_azimuthDegrees = 180.0;
        m_elevationDegrees = 0.0;
        break;
    case GeometryViewDirection::PositiveY:
        cameraAxis = QVector3D(0.0F, 1.0F, 0.0F);
        m_azimuthDegrees = 90.0;
        m_elevationDegrees = 0.0;
        break;
    case GeometryViewDirection::NegativeY:
        cameraAxis = QVector3D(0.0F, -1.0F, 0.0F);
        m_azimuthDegrees = -90.0;
        m_elevationDegrees = 0.0;
        break;
    case GeometryViewDirection::PositiveZ:
        cameraAxis = QVector3D(0.0F, 0.0F, 1.0F);
        viewUp = QVector3D(0.0F, 1.0F, 0.0F);
        m_azimuthDegrees = 0.0;
        m_elevationDegrees = 90.0;
        break;
    case GeometryViewDirection::NegativeZ:
        cameraAxis = QVector3D(0.0F, 0.0F, -1.0F);
        viewUp = QVector3D(0.0F, -1.0F, 0.0F);
        m_azimuthDegrees = 0.0;
        m_elevationDegrees = -90.0;
        break;
    }

    vtkCamera *camera = m_renderer->GetActiveCamera();
    const QVector3D center = m_scene->center();
    const QVector3D position = center
        + cameraAxis * qMax(1.0e-5F, m_scene->radius()) * 3.0F;
    camera->SetFocalPoint(center.x(), center.y(), center.z());
    camera->SetPosition(position.x(), position.y(), position.z());
    camera->SetViewUp(viewUp.x(), viewUp.y(), viewUp.z());
    camera->ParallelProjectionOn();
    m_renderer->ResetCamera();
    m_renderer->ResetCameraClippingRange();
    m_rollDegrees = 0.0;
    m_zoomFactor = 1.0;
    m_panOffset = {};
    result.handled = true;
    result.cameraChanged = true;
    result.renderRequested = true;
    return result;
}

WorkpieceInteractionResult WorkpieceInteractionController::handleKey(
    WorkpieceInteractionKey key, int viewportHeight)
{
    WorkpieceInteractionResult result;
    if (!m_renderer || !m_scene
        || m_scene->sceneKind() == WorkpieceSceneKind::None) return result;
    if (key == WorkpieceInteractionKey::Reset) return resetCamera();

    vtkCamera *camera = m_renderer->GetActiveCamera();
    constexpr double angleStep = 5.0;
    switch (key) {
    case WorkpieceInteractionKey::PitchUp:
        camera->Elevation(angleStep);
        m_elevationDegrees += angleStep;
        break;
    case WorkpieceInteractionKey::PitchDown:
        camera->Elevation(-angleStep);
        m_elevationDegrees -= angleStep;
        break;
    case WorkpieceInteractionKey::YawLeft:
        camera->Azimuth(angleStep);
        m_azimuthDegrees -= angleStep;
        break;
    case WorkpieceInteractionKey::YawRight:
        camera->Azimuth(-angleStep);
        m_azimuthDegrees += angleStep;
        break;
    case WorkpieceInteractionKey::RollLeft:
        camera->Roll(angleStep);
        m_rollDegrees += angleStep;
        break;
    case WorkpieceInteractionKey::RollRight:
        camera->Roll(-angleStep);
        m_rollDegrees -= angleStep;
        break;
    case WorkpieceInteractionKey::PanLeft:
        translateCameraByScreenPixels(-16.0, 0.0, viewportHeight);
        break;
    case WorkpieceInteractionKey::PanRight:
        translateCameraByScreenPixels(16.0, 0.0, viewportHeight);
        break;
    case WorkpieceInteractionKey::PanUp:
        translateCameraByScreenPixels(0.0, 16.0, viewportHeight);
        break;
    case WorkpieceInteractionKey::PanDown:
        translateCameraByScreenPixels(0.0, -16.0, viewportHeight);
        break;
    case WorkpieceInteractionKey::Reset:
        break;
    }
    camera->OrthogonalizeViewUp();
    m_renderer->ResetCameraClippingRange();
    m_scene->restoreGeometryDisplayMode();
    result.handled = true;
    result.cameraChanged = true;
    result.renderRequested = true;
    return result;
}

WorkpieceInteractionResult WorkpieceInteractionController::pointerPress(
    WorkpiecePointerButton button, bool shiftModifier,
    const QPoint &position, const QPointF &displayPosition)
{
    WorkpieceInteractionResult result;
    m_mousePressPosition = position;
    m_lastMousePosition = position;
    m_dragExceededThreshold = false;
    m_contextMenuCandidate = false;
    if (button == WorkpiecePointerButton::Left) {
        m_dragMode = shiftModifier ? DragMode::Pan : DragMode::Rotate;
    } else if (button == WorkpiecePointerButton::Middle) {
        m_dragMode = DragMode::Pan;
    } else if (button == WorkpiecePointerButton::Right) {
        if (pickCell(displayPosition) >= 0) m_dragMode = DragMode::Zoom;
        else {
            m_dragMode = DragMode::None;
            m_contextMenuCandidate = m_scene
                && m_scene->sceneKind() != WorkpieceSceneKind::None;
        }
    } else {
        m_dragMode = DragMode::None;
    }
    result.handled = true;
    return result;
}

WorkpieceInteractionResult WorkpieceInteractionController::pointerMove(
    const QPoint &position, int viewportHeight, int dragDistance)
{
    WorkpieceInteractionResult result;
    const QPoint delta = position - m_lastMousePosition;
    m_lastMousePosition = position;
    if (!m_dragExceededThreshold) {
        m_dragExceededThreshold =
            (position - m_mousePressPosition).manhattanLength() >= dragDistance;
        if (!m_dragExceededThreshold) {
            result.handled = true;
            return result;
        }
    }
    if (m_dragMode == DragMode::None || !m_renderer) {
        result.handled = true;
        return result;
    }

    vtkCamera *camera = m_renderer->GetActiveCamera();
    if (m_dragMode == DragMode::Rotate) {
        const double azimuthDelta = delta.x() * 0.55;
        const double elevationDelta = delta.y() * 0.55;
        camera->Azimuth(-azimuthDelta);
        camera->Elevation(elevationDelta);
        camera->OrthogonalizeViewUp();
        m_azimuthDegrees += azimuthDelta;
        m_elevationDegrees += elevationDelta;
    } else if (m_dragMode == DragMode::Pan) {
        double direction[3];
        double up[3];
        double right[3];
        camera->GetDirectionOfProjection(direction);
        camera->GetViewUp(up);
        vtkMath::Cross(direction, up, right);
        vtkMath::Normalize(right);
        vtkMath::Normalize(up);
        const double unitsPerPixel = 2.0 * camera->GetParallelScale()
            / qMax(1, viewportHeight);
        const double translation[3] = {
            (-delta.x() * right[0] + delta.y() * up[0]) * unitsPerPixel,
            (-delta.x() * right[1] + delta.y() * up[1]) * unitsPerPixel,
            (-delta.x() * right[2] + delta.y() * up[2]) * unitsPerPixel
        };
        double cameraPosition[3];
        double focalPoint[3];
        camera->GetPosition(cameraPosition);
        camera->GetFocalPoint(focalPoint);
        for (int axis = 0; axis < 3; ++axis) {
            cameraPosition[axis] += translation[axis];
            focalPoint[axis] += translation[axis];
        }
        camera->SetPosition(cameraPosition);
        camera->SetFocalPoint(focalPoint);
        m_panOffset += QPointF(delta.x(), delta.y());
    } else if (m_dragMode == DragMode::Zoom) {
        const double nextZoom = qBound(
            0.05, m_zoomFactor * std::exp(-delta.y() * 0.012), 40.0);
        camera->SetParallelScale(camera->GetParallelScale()
                                 * m_zoomFactor / nextZoom);
        m_zoomFactor = nextZoom;
    }
    m_renderer->ResetCameraClippingRange();
    result.handled = true;
    result.cameraChanged = true;
    result.renderRequested = true;
    return result;
}

WorkpieceInteractionResult WorkpieceInteractionController::pointerRelease(
    WorkpiecePointerButton button, const QPoint &position,
    const QPointF &displayPosition, int dragDistance)
{
    WorkpieceInteractionResult result;
    const bool wasClick = !m_dragExceededThreshold
        && (position - m_mousePressPosition).manhattanLength() < dragDistance;
    if (button == WorkpiecePointerButton::Left && wasClick && m_scene
        && m_scene->faceSelectionEnabled()) {
        result.selectionChanged = true;
        if (m_scene->sceneKind() == WorkpieceSceneKind::PointCloud) {
            m_scene->clearFaceSelection();
            result.selectionMessage = QStringLiteral("点云场景不支持三角面选取");
        } else if (m_scene->sceneKind() == WorkpieceSceneKind::Mesh) {
            const int cellId = pickCell(displayPosition);
            if (cellId < 0 || cellId >= m_scene->meshData().triangles.size()) {
                m_scene->clearFaceSelection();
                result.selectionMessage = QStringLiteral("未拾取到 STL 表面");
            } else {
                QVector<int> selected = ContinuousSurfaceSelector::select(
                    m_scene->meshData(), cellId);
                m_scene->setSelectedCellIds(std::move(selected));
                result.selectionSeedCellId = cellId;
                result.selectedCellCount =
                    m_scene->diagnostics().selectedCellIds.size();
                if (result.selectedCellCount > 0) {
                    result.selectionMessage =
                        QStringLiteral("已选中连续曲面：%1 个三角面")
                            .arg(result.selectedCellCount);
                } else {
                    result.selectionSeedCellId = -1;
                    result.selectionMessage =
                        QStringLiteral("STL 表面拾取结果为空");
                }
            }
        } else {
            result.selectionChanged = false;
        }
        result.renderRequested = result.selectionChanged;
    } else if (button == WorkpiecePointerButton::Right && wasClick
               && m_contextMenuCandidate) {
        result.contextMenuRequested = true;
    }
    m_dragMode = DragMode::None;
    m_contextMenuCandidate = false;
    m_dragExceededThreshold = false;
    result.handled = true;
    return result;
}

WorkpieceInteractionResult WorkpieceInteractionController::wheel(double steps)
{
    WorkpieceInteractionResult result;
    if (std::abs(steps) <= 1.0e-6 || !m_renderer) {
        result.handled = true;
        return result;
    }
    vtkCamera *camera = m_renderer->GetActiveCamera();
    const double nextZoom = qBound(
        0.05, m_zoomFactor * std::pow(1.15, steps), 40.0);
    camera->SetParallelScale(camera->GetParallelScale()
                             * m_zoomFactor / nextZoom);
    m_zoomFactor = nextZoom;
    m_renderer->ResetCameraClippingRange();
    result.handled = true;
    result.cameraChanged = true;
    result.renderRequested = true;
    return result;
}

WorkpieceInteractionState WorkpieceInteractionController::state() const
{
    WorkpieceInteractionState result;
    result.azimuthDegrees = m_azimuthDegrees;
    result.elevationDegrees = m_elevationDegrees;
    result.rollDegrees = m_rollDegrees;
    result.zoomFactor = m_zoomFactor;
    result.panOffset = m_panOffset;
    result.cameraViewState.azimuthDegrees = m_azimuthDegrees;
    result.cameraViewState.elevationDegrees = m_elevationDegrees;
    if (!m_renderer) return result;

    vtkCamera *camera = m_renderer->GetActiveCamera();
    double position[3];
    double focalPoint[3];
    double direction[3];
    double up[3];
    double right[3];
    camera->GetPosition(position);
    camera->GetFocalPoint(focalPoint);
    camera->GetDirectionOfProjection(direction);
    camera->GetViewUp(up);
    vtkMath::Cross(direction, up, right);
    vtkMath::Normalize(right);
    vtkMath::Normalize(up);
    result.cameraPosition = QVector3D(
        float(position[0]), float(position[1]), float(position[2]));
    result.cameraFocalPoint = QVector3D(
        float(focalPoint[0]), float(focalPoint[1]), float(focalPoint[2]));
    result.cameraViewUp = QVector3D(float(up[0]), float(up[1]), float(up[2]));
    result.cameraViewState.right = QVector3D(
        float(right[0]), float(right[1]), float(right[2]));
    result.cameraViewState.up = result.cameraViewUp;
    return result;
}

void WorkpieceInteractionController::shutdown()
{
    m_dragMode = DragMode::None;
    m_contextMenuCandidate = false;
    m_renderer = nullptr;
    m_scene = nullptr;
}

double WorkpieceInteractionController::worldUnitsPerScreenStep(
    double parallelScale, int viewportHeight, int pixelStep) noexcept
{
    if (!std::isfinite(parallelScale) || parallelScale <= 0.0
        || viewportHeight <= 0 || pixelStep <= 0) return 0.0;
    return 2.0 * parallelScale * double(pixelStep) / double(viewportHeight);
}

void WorkpieceInteractionController::translateCameraByScreenPixels(
    double horizontalPixels, double verticalPixels, int viewportHeight)
{
    if (!m_renderer) return;
    vtkCamera *camera = m_renderer->GetActiveCamera();
    const double stepPerPixel = worldUnitsPerScreenStep(
        camera->GetParallelScale(), viewportHeight, 1);
    if (stepPerPixel <= 0.0) return;

    double direction[3];
    double up[3];
    double right[3];
    camera->GetDirectionOfProjection(direction);
    camera->GetViewUp(up);
    vtkMath::Cross(direction, up, right);
    vtkMath::Normalize(right);
    vtkMath::Normalize(up);
    const double translation[3] = {
        (horizontalPixels * right[0] + verticalPixels * up[0]) * stepPerPixel,
        (horizontalPixels * right[1] + verticalPixels * up[1]) * stepPerPixel,
        (horizontalPixels * right[2] + verticalPixels * up[2]) * stepPerPixel
    };
    double cameraPosition[3];
    double focalPoint[3];
    camera->GetPosition(cameraPosition);
    camera->GetFocalPoint(focalPoint);
    for (int axis = 0; axis < 3; ++axis) {
        cameraPosition[axis] += translation[axis];
        focalPoint[axis] += translation[axis];
    }
    camera->SetPosition(cameraPosition);
    camera->SetFocalPoint(focalPoint);
    m_panOffset += QPointF(horizontalPixels, -verticalPixels);
}

int WorkpieceInteractionController::pickCell(
    const QPointF &displayPosition) const
{
    if (!m_scene || displayPosition.x() < 0.0 || displayPosition.y() < 0.0) {
        return -1;
    }
    return m_scene->pickGeometryCell(displayPosition);
}

} // namespace newvisi
