#include "pages/task_execution/overlays/SimulationOverlayModel.h"

#include "models/AppStatusModel.h"
#include "pages/task_execution/SimulationController.h"
#include "rendering/SimulationViewport.h"

#include <QtGlobal>

namespace newvisi {

SimulationOverlayModel::SimulationOverlayModel(SimulationController &controller,
                                               AppStatusModel *appStatusModel,
                                               QObject *parent)
    : QObject(parent)
    , m_controller(controller)
    , m_appStatusModel(appStatusModel)
{
    if (const SimulationViewport *viewport = controller.viewport()) {
        const MuJoCoScene::CameraState camera = viewport->cameraState();
        m_cameraAzimuth = camera.azimuthDegrees;
        m_cameraElevation = camera.elevationDegrees;
    }

    connect(&m_controller, &SimulationController::stateChanged,
            this, [this] { syncSimulationState(); });
    connect(&m_controller, &SimulationController::cameraOrientationChanged,
            this, [this](double azimuth, double elevation) {
                if (qFuzzyCompare(m_cameraAzimuth + 1.0, azimuth + 1.0)
                    && qFuzzyCompare(m_cameraElevation + 1.0, elevation + 1.0)) {
                    return;
                }
                m_cameraAzimuth = azimuth;
                m_cameraElevation = elevation;
                emit cameraChanged(azimuth, elevation);
            });
    if (SimulationViewport *viewport = controller.viewport()) {
        connect(viewport, &SimulationViewport::frameRendered,
                this, [this](quint64) {
                    if (!m_viewportActive) return;
                    ++m_framesInCurrentSample;
                    m_hasRenderedFrameSinceActivation = true;
                });
    }
    m_frameRateTimer.setInterval(1000);
    m_frameRateTimer.setTimerType(Qt::CoarseTimer);
    connect(&m_frameRateTimer, &QTimer::timeout,
            this, &SimulationOverlayModel::sampleFramesPerSecond);
    if (m_appStatusModel) {
        connect(m_appStatusModel, &AppStatusModel::telemetryChanged,
                this, &SimulationOverlayModel::syncTelemetry);
    }
    syncSimulationState();
    syncTelemetry();
}

QString SimulationOverlayModel::framesPerSecondText() const
{
    return m_framesPerSecond < 0
        ? QStringLiteral("FPS: --")
        : QStringLiteral("FPS: %1").arg(m_framesPerSecond);
}

void SimulationOverlayModel::setViewportActive(bool active)
{
    if (active == m_viewportActive) return;
    m_viewportActive = active;
    m_framesInCurrentSample = 0;
    m_hasRenderedFrameSinceActivation = false;
    if (!active) {
        m_frameRateTimer.stop();
    } else {
        m_frameRateTimer.start();
    }
    if (m_framesPerSecond != -1) {
        m_framesPerSecond = -1;
        emit framesPerSecondChanged();
    }
}

void SimulationOverlayModel::sampleFramesPerSecond()
{
    if (!m_viewportActive || !m_hasRenderedFrameSinceActivation) return;
    const int nextFramesPerSecond = m_framesInCurrentSample;
    m_framesInCurrentSample = 0;
    if (nextFramesPerSecond == m_framesPerSecond) return;
    m_framesPerSecond = nextFramesPerSecond;
    emit framesPerSecondChanged();
}

void SimulationOverlayModel::resetSimulation()
{
    const OperationResult result = m_controller.resetSimulation();
    if (!result) {
        publishFailure(QStringLiteral("复位"), result.message);
        return;
    }
    setActionFeedback(QStringLiteral("仿真已复位"));
}

void SimulationOverlayModel::togglePlayback()
{
    const OperationResult result = m_controller.state() == SimulationController::State::Running
        ? m_controller.pauseSimulation() : m_controller.resumeSimulation();
    if (!result) {
        publishFailure(m_playbackRunning ? QStringLiteral("暂停") : QStringLiteral("播放"),
                       result.message);
        return;
    }
    setActionFeedback(m_controller.state() == SimulationController::State::Running
                          ? QStringLiteral("仿真运行") : QStringLiteral("仿真暂停"));
}

void SimulationOverlayModel::requestStepBackward()
{
    requestUnavailableStep(QStringLiteral("步退"));
}

void SimulationOverlayModel::requestStepForward()
{
    requestUnavailableStep(QStringLiteral("步进"));
}

void SimulationOverlayModel::setSimulationSpeed(int value)
{
    const int bounded = qBound(1, value, 10);
    if (bounded == m_simulationSpeed) return;
    m_simulationSpeed = bounded;
    emit speedChanged();
}

void SimulationOverlayModel::setStepSpeed(int value)
{
    const int bounded = qBound(1, value, 10);
    if (bounded == m_stepSpeed) return;
    m_stepSpeed = bounded;
    emit speedChanged();
}

void SimulationOverlayModel::syncSimulationState()
{
    QString nextRobotStatus;
    switch (m_controller.state()) {
    case SimulationController::State::Unloaded:
        nextRobotStatus = QStringLiteral("未接入");
        break;
    case SimulationController::State::Loading:
        nextRobotStatus = QStringLiteral("加载中");
        break;
    case SimulationController::State::OfflineReady:
        nextRobotStatus = QStringLiteral("离线预览");
        break;
    case SimulationController::State::Paused:
        nextRobotStatus = QStringLiteral("仿真就绪");
        break;
    case SimulationController::State::Running:
        nextRobotStatus = QStringLiteral("仿真运行");
        break;
    case SimulationController::State::Error:
        nextRobotStatus = QStringLiteral("异常");
        break;
    }

    const bool nextRunning = m_controller.state() == SimulationController::State::Running;
    if (nextRobotStatus != m_robotStatus) {
        m_robotStatus = nextRobotStatus;
        emit systemStatusChanged();
    }
    if (nextRunning != m_playbackRunning) {
        m_playbackRunning = nextRunning;
        emit playbackChanged();
    }
}

void SimulationOverlayModel::syncTelemetry()
{
    QString nextTcp = QStringLiteral("TCP X: -- Y: -- Z: -- Rx: -- Ry: -- Rz: --");
    QString nextElectric = QStringLiteral("电流: -- A | 电压: -- V");
    QString nextSource = QStringLiteral("未接入");
    QString nextTone = QStringLiteral("warning");
    if (m_appStatusModel) {
        nextTcp = m_appStatusModel->tcpText();
        nextElectric = m_appStatusModel->electricText();
        switch (m_appStatusModel->telemetryMode()) {
        case AppStatusModel::TelemetryMode::Unavailable:
            nextSource = QStringLiteral("未接入");
            break;
        case AppStatusModel::TelemetryMode::Demo:
            nextSource = QStringLiteral("演示");
            break;
        case AppStatusModel::TelemetryMode::LiveNoData:
            nextSource = QStringLiteral("实时/暂无数据");
            break;
        case AppStatusModel::TelemetryMode::Live:
            nextSource = QStringLiteral("实时");
            nextTone = QStringLiteral("ok");
            break;
        case AppStatusModel::TelemetryMode::Disconnected:
            nextSource = QStringLiteral("断连");
            nextTone = QStringLiteral("error");
            break;
        }
    }

    if (nextTcp == m_tcpText && nextElectric == m_electricText
        && nextSource == m_telemetrySourceText && nextTone == m_telemetryTone) {
        return;
    }
    m_tcpText = nextTcp;
    m_electricText = nextElectric;
    m_telemetrySourceText = nextSource;
    m_telemetryTone = nextTone;
    emit telemetryChanged();
}

void SimulationOverlayModel::setActionFeedback(const QString &feedback)
{
    if (feedback == m_actionFeedback) return;
    m_actionFeedback = feedback;
    emit actionFeedbackChanged(feedback);
}

void SimulationOverlayModel::publishFailure(const QString &action,
                                            const QString &message)
{
    const QString feedback = QStringLiteral("%1失败：%2").arg(
        action, message.trimmed().isEmpty() ? QStringLiteral("未接入") : message.trimmed());
    setActionFeedback(feedback);
    emit logMessage(feedback, QStringLiteral("WARN"));
}

void SimulationOverlayModel::requestUnavailableStep(const QString &action)
{
    const QString feedback = QStringLiteral("%1未接入").arg(action);
    setActionFeedback(feedback);
    emit logMessage(feedback, QStringLiteral("WARN"));
}

} // namespace newvisi
