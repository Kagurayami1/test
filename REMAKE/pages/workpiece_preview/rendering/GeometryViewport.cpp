#include "pages/workpiece_preview/rendering/GeometryViewport.h"

#include <QApplication>
#include <QKeyEvent>
#include <QMetaObject>
#include <QMouseEvent>
#include <QThread>
#include <QWheelEvent>

#include <vtkAutoInit.h>
#include <vtkGenericOpenGLRenderWindow.h>
#include <vtkRenderer.h>

#include <optional>
#include <utility>

VTK_MODULE_INIT(vtkRenderingOpenGL2)
VTK_MODULE_INIT(vtkRenderingFreeType)
VTK_MODULE_INIT(vtkInteractionStyle)

namespace newvisi {
namespace {

std::optional<WorkpieceInteractionKey> interactionKey(int qtKey)
{
    switch (qtKey) {
    case Qt::Key_W: return WorkpieceInteractionKey::PitchUp;
    case Qt::Key_S: return WorkpieceInteractionKey::PitchDown;
    case Qt::Key_Q: return WorkpieceInteractionKey::YawLeft;
    case Qt::Key_E: return WorkpieceInteractionKey::YawRight;
    case Qt::Key_A: return WorkpieceInteractionKey::RollLeft;
    case Qt::Key_D: return WorkpieceInteractionKey::RollRight;
    case Qt::Key_Space: return WorkpieceInteractionKey::Reset;
    case Qt::Key_Left: return WorkpieceInteractionKey::PanLeft;
    case Qt::Key_Right: return WorkpieceInteractionKey::PanRight;
    case Qt::Key_Up: return WorkpieceInteractionKey::PanUp;
    case Qt::Key_Down: return WorkpieceInteractionKey::PanDown;
    default: return std::nullopt;
    }
}

WorkpiecePointerButton pointerButton(Qt::MouseButton button)
{
    switch (button) {
    case Qt::LeftButton: return WorkpiecePointerButton::Left;
    case Qt::MiddleButton: return WorkpiecePointerButton::Middle;
    case Qt::RightButton: return WorkpiecePointerButton::Right;
    default: return WorkpiecePointerButton::None;
    }
}

} // namespace

GeometryViewport::GeometryViewport(QWidget *parent)
    : VtkViewportBase(parent)
    , m_scene(std::make_unique<WorkpieceGeometryScene>(vtkRendererInstance()))
    , m_interaction(std::make_unique<WorkpieceInteractionController>(
          vtkRendererInstance(), m_scene.get()))
{
    setObjectName(QStringLiteral("geometryViewport"));
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
    setFocusPolicy(Qt::StrongFocus);
    setMouseTracking(true);
    vtkRendererInstance()->SetBackground(0.015, 0.02, 0.025);
    vtkRendererInstance()->SetUseDepthPeeling(false);
}

GeometryViewport::~GeometryViewport()
{
    shutdown();
}

OperationResult GeometryViewport::setMesh(MeshData mesh)
{
    if (isShutdown()) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("几何视口已关闭"));
    }
    if (mesh.triangles.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("STL 网格为空"));
    }
    m_scene->setMesh(std::move(mesh));
    ++m_sceneRevision;
    resetCamera();
    setFocus(Qt::OtherFocusReason);
    emit sceneChanged(sceneKind(), m_sceneRevision);
    return OperationResult::success();
}

OperationResult GeometryViewport::setPointCloud(PointCloudData cloud)
{
    if (isShutdown()) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("几何视口已关闭"));
    }
    if (cloud.points.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("PCD 点云为空"));
    }
    m_scene->setPointCloud(std::move(cloud));
    ++m_sceneRevision;
    resetCamera();
    setFocus(Qt::OtherFocusReason);
    emit sceneChanged(sceneKind(), m_sceneRevision);
    return OperationResult::success();
}

void GeometryViewport::clearScene()
{
    if (!m_scene) return;
    m_scene->clear();
    ++m_sceneRevision;
    emit sceneChanged(sceneKind(), m_sceneRevision);
    requestRender();
}

void GeometryViewport::setWelds(QVector<WeldSeam> seams)
{
    if (!m_scene) return;
    m_scene->setWelds(std::move(seams));
    requestRender();
}

OperationResult GeometryViewport::highlightWeld(int index)
{
    if (!m_scene || !m_scene->highlightWeld(index)) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("焊缝索引无效"));
    }
    requestRender();
    return OperationResult::success();
}

OperationResult GeometryViewport::showAllWelds()
{
    if (!m_scene || !m_scene->showAllWelds()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("当前工件没有可显示的焊缝"));
    }
    resetCamera();
    return OperationResult::success();
}

void GeometryViewport::hideWelds()
{
    if (!m_scene) return;
    m_scene->hideWelds();
    requestRender();
}

void GeometryViewport::resetCamera()
{
    if (!m_interaction) return;
    applyInteractionResult(m_interaction->resetCamera());
}

void GeometryViewport::setPresetView(GeometryViewDirection direction)
{
    if (isShutdown() || !m_interaction) return;
    const WorkpieceInteractionResult result =
        m_interaction->setPresetView(direction);
    applyInteractionResult(result);
    if (!result.handled) return;
    setFocus(Qt::OtherFocusReason);
    emit presetViewChanged(direction);
}

void GeometryViewport::setTrackballVisible(bool visible)
{
    if (!m_scene || m_scene->trackballVisible() == visible) return;
    m_scene->setTrackballVisible(visible);
    requestRender();
    emit trackballVisibilityChanged(visible);
}

void GeometryViewport::setWireframeMode(bool enabled)
{
    if (!m_scene || m_scene->wireframeMode() == enabled) return;
    m_scene->setWireframeMode(enabled);
    requestRender();
    emit wireframeModeChanged(enabled);
}

void GeometryViewport::setFaceSelectionEnabled(bool enabled)
{
    if (!m_scene || m_scene->faceSelectionEnabled() == enabled) return;
    const bool hadSelection = selectedFaceCount() > 0;
    m_scene->setFaceSelectionEnabled(enabled);
    if (hadSelection) requestRender();
    emit faceSelectionEnabledChanged(enabled);
}

void GeometryViewport::clearFaceSelection()
{
    if (!m_scene || selectedFaceCount() == 0) return;
    m_scene->clearFaceSelection();
    requestRender();
}

void GeometryViewport::shutdown()
{
    if (thread() != QThread::currentThread()) {
        QMetaObject::invokeMethod(this, &GeometryViewport::shutdown,
                                  Qt::BlockingQueuedConnection);
        return;
    }
    if (isShutdown()) return;
    if (m_interaction) m_interaction->shutdown();
    if (m_scene) m_scene->shutdown();
    VtkViewportBase::shutdown();
}

GeometryViewport::SceneKind GeometryViewport::sceneKind() const noexcept
{
    return m_scene ? static_cast<SceneKind>(m_scene->sceneKind())
                   : SceneKind::None;
}

int GeometryViewport::weldCount() const noexcept
{
    return m_scene ? m_scene->weldCount() : 0;
}

int GeometryViewport::highlightedWeldIndex() const noexcept
{
    return m_scene ? m_scene->highlightedWeldIndex() : -1;
}

GeometryViewport::WeldDisplayMode GeometryViewport::weldDisplayMode() const noexcept
{
    return m_scene
        ? static_cast<WeldDisplayMode>(m_scene->weldDisplayMode())
        : WeldDisplayMode::Hidden;
}

WorkpieceGeometrySceneDiagnostics GeometryViewport::sceneDiagnostics() const noexcept
{
    return m_scene ? m_scene->diagnostics()
                   : WorkpieceGeometrySceneDiagnostics{};
}

WorkpieceInteractionState GeometryViewport::interactionState() const
{
    return m_interaction ? m_interaction->state() : WorkpieceInteractionState{};
}

double GeometryViewport::azimuthDegrees() const noexcept
{
    return interactionState().azimuthDegrees;
}

double GeometryViewport::elevationDegrees() const noexcept
{
    return interactionState().elevationDegrees;
}

double GeometryViewport::zoomFactor() const noexcept
{
    return interactionState().zoomFactor;
}

QPointF GeometryViewport::panOffset() const noexcept
{
    return interactionState().panOffset;
}

double GeometryViewport::rollDegrees() const noexcept
{
    return interactionState().rollDegrees;
}

bool GeometryViewport::trackballVisible() const noexcept
{
    return m_scene && m_scene->trackballVisible();
}

bool GeometryViewport::wireframeMode() const noexcept
{
    return m_scene && m_scene->wireframeMode();
}

bool GeometryViewport::faceSelectionEnabled() const noexcept
{
    return m_scene && m_scene->faceSelectionEnabled();
}

QVector3D GeometryViewport::trackballCenter() const noexcept
{
    return m_scene ? m_scene->center() : QVector3D{};
}

double GeometryViewport::trackballRadius() const noexcept
{
    return m_scene ? m_scene->trackballRadius() : 0.0;
}

int GeometryViewport::selectedFaceCount() const noexcept
{
    return sceneDiagnostics().selectedCellIds.size();
}

QVector<int> GeometryViewport::selectedFaceIds() const
{
    return sceneDiagnostics().selectedCellIds;
}

QVector3D GeometryViewport::cameraPosition() const
{
    return interactionState().cameraPosition;
}

QVector3D GeometryViewport::cameraFocalPoint() const
{
    return interactionState().cameraFocalPoint;
}

QVector3D GeometryViewport::cameraViewUp() const
{
    return interactionState().cameraViewUp;
}

VtkCameraViewState GeometryViewport::cameraViewState() const
{
    return interactionState().cameraViewState;
}

double GeometryViewport::worldUnitsPerScreenStep(double parallelScale,
                                                 int viewportHeight,
                                                 int pixelStep) noexcept
{
    return WorkpieceInteractionController::worldUnitsPerScreenStep(
        parallelScale, viewportHeight, pixelStep);
}

void GeometryViewport::keyPressEvent(QKeyEvent *event)
{
    if (isShutdown() || sceneKind() == SceneKind::None || !m_interaction
        || event->modifiers().testFlag(Qt::ControlModifier)
        || event->modifiers().testFlag(Qt::AltModifier)) {
        QVTKOpenGLNativeWidget::keyPressEvent(event);
        return;
    }
    const std::optional<WorkpieceInteractionKey> command =
        interactionKey(event->key());
    if (!command.has_value()) {
        QVTKOpenGLNativeWidget::keyPressEvent(event);
        return;
    }
    applyInteractionResult(m_interaction->handleKey(*command, height()));
    event->accept();
}

void GeometryViewport::mousePressEvent(QMouseEvent *event)
{
    setFocus(Qt::MouseFocusReason);
    const QPoint position = event->position().toPoint();
    applyInteractionResult(m_interaction->pointerPress(
        pointerButton(event->button()),
        event->modifiers().testFlag(Qt::ShiftModifier),
        position, displayPosition(position)));
    event->accept();
}

void GeometryViewport::mouseReleaseEvent(QMouseEvent *event)
{
    const QPoint position = event->position().toPoint();
    applyInteractionResult(m_interaction->pointerRelease(
        pointerButton(event->button()), position, displayPosition(position),
        QApplication::startDragDistance()), position);
    event->accept();
}

void GeometryViewport::mouseMoveEvent(QMouseEvent *event)
{
    applyInteractionResult(m_interaction->pointerMove(
        event->position().toPoint(), height(), QApplication::startDragDistance()));
    event->accept();
}

void GeometryViewport::wheelEvent(QWheelEvent *event)
{
    setFocus(Qt::MouseFocusReason);
    applyInteractionResult(m_interaction->wheel(
        event->angleDelta().y() / 120.0));
    event->accept();
}

QPointF GeometryViewport::displayPosition(const QPoint &position) const
{
    if (!vtkRenderWindowInstance() || !isVisible() || !hasActiveOpenGlContext()) {
        return QPointF(-1.0, -1.0);
    }
    int *renderSize = vtkRenderWindowInstance()->GetSize();
    if (!renderSize || renderSize[0] <= 0 || renderSize[1] <= 0
        || width() <= 0 || height() <= 0) return QPointF(-1.0, -1.0);
    const double x = double(position.x()) * renderSize[0] / double(width());
    const double y = double(height() - 1 - position.y())
        * renderSize[1] / double(height());
    return QPointF(x, y);
}

void GeometryViewport::applyInteractionResult(
    const WorkpieceInteractionResult &result, const QPoint &contextPosition)
{
    if (result.cameraChanged) publishCamera();
    if (result.selectionChanged) {
        emit faceSelectionChanged(result.selectionSeedCellId,
                                  result.selectedCellCount,
                                  result.selectionMessage);
    }
    if (result.contextMenuRequested) {
        emit contextMenuRequested(mapToGlobal(contextPosition));
    }
    if (result.renderRequested) requestRender();
}

void GeometryViewport::publishCamera()
{
    const WorkpieceInteractionState current = interactionState();
    emit cameraViewStateChanged(current.cameraViewState);
    emit cameraChanged(current.azimuthDegrees, current.elevationDegrees,
                       current.zoomFactor, current.panOffset);
}

} // namespace newvisi
