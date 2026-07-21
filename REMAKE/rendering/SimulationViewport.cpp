#include "rendering/SimulationViewport.h"

#include <QMouseEvent>
#include <QOpenGLContext>
#include <QOpenGLFunctions>
#include <QPainter>
#include <QSurfaceFormat>
#include <QWheelEvent>

#include <cmath>

namespace newvisi {

int SimulationViewport::configuredMsaaSampleCount()
{
    bool valid = false;
    const int configured = qEnvironmentVariableIntValue(
        "NEWVISI_SIMULATION_MSAA_SAMPLES", &valid);
    if (!valid) return DefaultMsaaSampleCount;
    switch (configured) {
    case 0:
    case 2:
    case 4:
    case 8:
        return configured;
    default:
        return DefaultMsaaSampleCount;
    }
}

SimulationViewport::SimulationViewport(QWidget *parent)
    : QOpenGLWidget(parent)
    , m_requestedMsaaSampleCount(configuredMsaaSampleCount())
{
    QSurfaceFormat requestedFormat = format();
    requestedFormat.setSamples(m_requestedMsaaSampleCount);
    setFormat(requestedFormat);
    setObjectName(QStringLiteral("simulationViewport"));
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);
    setMinimumSize(0, 0);
    setFocusPolicy(Qt::StrongFocus);
    setMouseTracking(true);
    setUpdateBehavior(QOpenGLWidget::NoPartialUpdate);
    m_lastPublishedCamera = cameraState();
}

SimulationViewport::~SimulationViewport()
{
    shutdown();
}

OperationResult SimulationViewport::adoptScene(
    std::unique_ptr<MuJoCoScene> scene,
    const SimulationModelDescriptor &descriptor)
{
    if (!scene || !scene->isSceneReady()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("不能安装未初始化的 MuJoCo 场景"));
    }
    releaseSceneRenderer();
    m_scene = std::move(scene);
    m_descriptor = descriptor;
    m_offlineInspection = {};
    m_message.clear();
    m_lastRenderingError.clear();
    m_lastPublishedCamera = m_scene->cameraState();
    emit cameraOrientationChanged(m_lastPublishedCamera.azimuthDegrees,
                                  m_lastPublishedCamera.elevationDegrees);
    update();
    return OperationResult::success();
}

void SimulationViewport::showOfflineModel(
    const SimulationModelDescriptor &descriptor,
    const SimulationModelInspection &inspection,
    const QString &message)
{
    if (m_scene) return;
    m_descriptor = descriptor;
    m_offlineInspection = inspection;
    m_message = message;
    update();
}

void SimulationViewport::showMessage(const QString &message)
{
    if (m_scene) return;
    m_message = message;
    update();
}

void SimulationViewport::releaseSceneRenderer()
{
    if (!m_scene || !m_scene->isRendererReady()) return;
    QOpenGLContext *glContext = context();
    if (glContext && glContext->isValid()) {
        makeCurrent();
        if (QOpenGLContext::currentContext() == glContext) {
            m_scene->releaseRenderer();
            doneCurrent();
            return;
        }
    }
    // An invalid/lost context has already reclaimed its GL allocations.
    m_scene->abandonRenderer();
}

void SimulationViewport::clearScene()
{
    releaseSceneRenderer();
    if (m_scene) m_scene->release();
    m_scene.reset();
    m_descriptor = {};
    m_offlineInspection = {};
    m_message = QStringLiteral("3D机器人焊接仿真视图");
    update();
}

void SimulationViewport::shutdown()
{
    if (m_shutdown) return;
    m_shutdown = true;
    m_renderingEnabled = false;
    if (context()) {
        disconnect(context(), &QOpenGLContext::aboutToBeDestroyed,
                   this, &SimulationViewport::cleanupOpenGlContext);
    }
    clearScene();
}

void SimulationViewport::setRenderingEnabled(bool enabled)
{
    if (m_renderingEnabled == enabled) return;
    m_renderingEnabled = enabled;
    if (enabled) update();
}

void SimulationViewport::initializeGL()
{
    ++m_contextGeneration;
    m_contextCleanupInProgress = false;
    m_actualMsaaSampleCount = -1;
    if (context()) {
        connect(context(), &QOpenGLContext::aboutToBeDestroyed,
                this, &SimulationViewport::cleanupOpenGlContext,
                Qt::ConnectionType(Qt::DirectConnection | Qt::UniqueConnection));
        context()->functions()->glClearColor(0.015F, 0.02F, 0.025F, 1.0F);
    }
    emit openGlContextCreated(m_contextGeneration);
}

void SimulationViewport::cleanupOpenGlContext()
{
    if (m_contextCleanupInProgress) return;
    m_contextCleanupInProgress = true;
    if (m_scene && m_scene->isRendererReady()) {
        makeCurrent();
        if (QOpenGLContext::currentContext() == context()) {
            m_scene->releaseRenderer();
            doneCurrent();
        } else {
            m_scene->abandonRenderer();
        }
    }
    m_actualMsaaSampleCount = -1;
    emit openGlContextReleased(m_contextGeneration);
    m_contextCleanupInProgress = false;
}

void SimulationViewport::paintGL()
{
    if (context()) {
        QOpenGLFunctions *functions = context()->functions();
        functions->glBindFramebuffer(GL_FRAMEBUFFER, defaultFramebufferObject());
        updateActualMsaaSampleCount();
        functions->glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    }
    if (m_renderingEnabled && m_scene && m_scene->isSceneReady()) {
        const qreal scale = devicePixelRatioF();
        const int widthPixels = qMax(1, qRound(width() * scale));
        const int heightPixels = qMax(1, qRound(height() * scale));
        OperationResult result = m_scene->ensureRenderer();
        if (result && context()) {
            QOpenGLFunctions *functions = context()->functions();
            functions->glBindFramebuffer(GL_FRAMEBUFFER, defaultFramebufferObject());
            updateActualMsaaSampleCount();
            if (m_actualMsaaSampleCount > 0) functions->glEnable(GL_MULTISAMPLE);
            functions->glViewport(0, 0, widthPixels, heightPixels);
            functions->glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        }
        if (result) result = m_scene->render(widthPixels, heightPixels);
        if (result) {
            m_lastRenderingError.clear();
            ++m_renderedFrameCount;
            emit frameRendered(m_renderedFrameCount);
            return;
        }
        if (m_lastRenderingError != result.message) {
            m_lastRenderingError = result.message;
            emit renderingError(result.message);
        }
    }
    drawFallback();
}

void SimulationViewport::updateActualMsaaSampleCount()
{
    if (!context()) return;
    GLint sampleBuffers = 0;
    GLint samples = 0;
    QOpenGLFunctions *functions = context()->functions();
    functions->glGetIntegerv(GL_SAMPLE_BUFFERS, &sampleBuffers);
    functions->glGetIntegerv(GL_SAMPLES, &samples);
    const int actual = sampleBuffers > 0 ? qMax(0, int(samples)) : 0;
    if (actual == m_actualMsaaSampleCount) return;
    m_actualMsaaSampleCount = actual;
    emit multisamplingConfigured(m_requestedMsaaSampleCount,
                                 m_actualMsaaSampleCount);
}

void SimulationViewport::drawFallback()
{
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing, true);
    painter.fillRect(rect(), QColor(QStringLiteral("#020508")));

    const QString fallbackMessage = m_lastRenderingError.isEmpty()
                                        ? m_message
                                        : QStringLiteral("仿真渲染失败：%1")
                                              .arg(m_lastRenderingError);
    if (!fallbackMessage.isEmpty()) {
        painter.setPen(QColor(QStringLiteral("#7890a3")));
        QFont font = painter.font();
        font.setPointSize(qMax(10, qMin(18, width() / 36)));
        font.setBold(true);
        painter.setFont(font);
        painter.drawText(rect().adjusted(24, 24, -24, -24),
                         Qt::AlignCenter | Qt::TextWordWrap, fallbackMessage);
    }
}

void SimulationViewport::mousePressEvent(QMouseEvent *event)
{
    setFocus(Qt::MouseFocusReason);
    m_lastMousePosition = event->position().toPoint();
    if (event->button() == Qt::LeftButton) {
        m_dragMode = event->modifiers().testFlag(Qt::ShiftModifier)
                         ? DragMode::Pan : DragMode::Rotate;
    } else if (event->button() == Qt::MiddleButton) {
        m_dragMode = DragMode::Pan;
    } else if (event->button() == Qt::RightButton) {
        m_dragMode = DragMode::Zoom;
    }
    event->accept();
}

void SimulationViewport::mouseReleaseEvent(QMouseEvent *event)
{
    m_dragMode = DragMode::None;
    event->accept();
}

void SimulationViewport::mouseMoveEvent(QMouseEvent *event)
{
    if (m_dragMode == DragMode::None || !m_scene) {
        m_lastMousePosition = event->position().toPoint();
        QOpenGLWidget::mouseMoveEvent(event);
        return;
    }
    const QPoint current = event->position().toPoint();
    const QPoint delta = current - m_lastMousePosition;
    m_lastMousePosition = current;
    MuJoCoScene::CameraAction action = MuJoCoScene::CameraAction::Rotate;
    if (m_dragMode == DragMode::Pan) action = MuJoCoScene::CameraAction::Pan;
    if (m_dragMode == DragMode::Zoom) action = MuJoCoScene::CameraAction::Zoom;
    m_scene->moveCamera(action,
                        double(delta.x()) / qMax(1, width()),
                        double(delta.y()) / qMax(1, height()));
    publishCameraIfChanged();
    update();
    event->accept();
}

void SimulationViewport::wheelEvent(QWheelEvent *event)
{
    if (!m_scene) {
        QOpenGLWidget::wheelEvent(event);
        return;
    }
    const double steps = event->angleDelta().y() / 120.0;
    if (std::abs(steps) > 1.0e-6) {
        m_scene->moveCamera(MuJoCoScene::CameraAction::Zoom, 0.0, -steps * 0.08);
        publishCameraIfChanged();
        update();
    }
    event->accept();
}

void SimulationViewport::setCameraOrientation(double azimuthDegrees,
                                              double elevationDegrees)
{
    if (!m_scene) return;
    m_scene->setCameraOrientation(azimuthDegrees, elevationDegrees);
    publishCameraIfChanged();
    update();
}

MuJoCoScene::CameraState SimulationViewport::cameraState() const noexcept
{
    return m_scene ? m_scene->cameraState() : MuJoCoScene::CameraState{};
}

void SimulationViewport::publishCameraIfChanged()
{
    const MuJoCoScene::CameraState current = cameraState();
    if (qFuzzyCompare(current.azimuthDegrees + 1.0,
                      m_lastPublishedCamera.azimuthDegrees + 1.0)
        && qFuzzyCompare(current.elevationDegrees + 1.0,
                         m_lastPublishedCamera.elevationDegrees + 1.0)) {
        return;
    }
    m_lastPublishedCamera = current;
    emit cameraOrientationChanged(current.azimuthDegrees,
                                  current.elevationDegrees);
}

} // namespace newvisi
