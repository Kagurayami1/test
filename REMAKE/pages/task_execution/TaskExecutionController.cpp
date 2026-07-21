#include "pages/task_execution/TaskExecutionController.h"

#include "pages/task_execution/SimulationController.h"
#include "services/AppLogService.h"

#include <QVariantList>
#include <utility>

namespace newvisi {
namespace {

QString defaultParameterPath()
{
    return QStringLiteral(":/resources/demo/task_controls.json");
}

bool isTerminal(ExecutionState state)
{
    return state == ExecutionState::Completed || state == ExecutionState::Failed;
}

} // namespace

TaskExecutionController::TaskExecutionController(SimulationController &simulation,
                                                 AppLogService &logService,
                                                 QString controlParametersPath,
                                                 QObject *parent)
    : QObject(parent)
    , m_simulation(simulation)
    , m_logService(logService)
    , m_stateMachine(this)
    , m_parameterStore(controlParametersPath.trimmed().isEmpty()
                           ? defaultParameterPath() : std::move(controlParametersPath),
                       true)
    , m_axisMonitorModel(this)
    , m_captureExecutor(this)
{
    m_captureTimeoutTimer.setSingleShot(true);
    m_demoCompletionTimer.setSingleShot(true);
    m_executionTimeoutTimer.setSingleShot(true);
    connect(&m_captureTimeoutTimer, &QTimer::timeout,
            this, &TaskExecutionController::captureTimedOut);
    connect(&m_demoCompletionTimer, &QTimer::timeout,
            this, &TaskExecutionController::finishDemoTask);
    connect(&m_executionTimeoutTimer, &QTimer::timeout,
            this, &TaskExecutionController::executionTimedOut);
    connect(&m_stateMachine, &ExecutionStateMachine::stateChanged,
            this, [this](ExecutionState, ExecutionState) {
                emit presentationChanged();
            });
    connect(&m_simulation, &SimulationController::stateChanged,
            this, [this](SimulationController::State) {
                synchronizeSimulationState();
                emit presentationChanged();
            });
}

TaskExecutionController::~TaskExecutionController()
{
    shutdown();
}

OperationResult TaskExecutionController::activate()
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("任务控制器已经关闭"));
    }
    m_active = true;
    if (!m_configurationLoaded) {
        const OperationResult result = loadControlConfiguration();
        if (!result) {
            m_active = false;
            return result;
        }
    }
    emit presentationChanged();
    return OperationResult::success();
}

void TaskExecutionController::deactivate()
{
    if (!m_active) return;
    endJog(QStringLiteral("页面停用"));
    cancelCameraCapture(QStringLiteral("页面停用，采集已取消"));
    if (canStop()) stopExecution();
    m_active = false;
    emit presentationChanged();
}

void TaskExecutionController::shutdown()
{
    if (m_shutdown) return;
    deactivate();
    m_shutdown = true;
    ++m_captureGeneration;
    if (m_captureHandle) m_captureHandle->cancel();
    m_captureTimeoutTimer.stop();
    m_demoCompletionTimer.stop();
    m_executionTimeoutTimer.stop();
    m_captureExecutor.shutdown(5000);
    m_captureHandle = nullptr;
}

OperationResult TaskExecutionController::loadControlConfiguration()
{
    QVariantMap values;
    const OperationResult result = m_parameterStore.load(values);
    if (!result) {
        logResult(QStringLiteral("control-config"), result);
        return result;
    }

    const QStringList numericKeys = {QStringLiteral("welding_current"),
                                     QStringLiteral("welding_voltage"),
                                     QStringLiteral("welding_speed"),
                                     QStringLiteral("weave_amplitude")};
    for (const QString &key : numericKeys) {
        bool ok = false;
        values.value(key).toDouble(&ok);
        if (!ok) {
            const OperationResult invalid = OperationResult::failure(
                ErrorCode::InvalidFormat,
                QStringLiteral("右侧控制演示参数字段无效：%1").arg(key));
            logResult(QStringLiteral("control-config"), invalid);
            return invalid;
        }
    }
    QStringList axes;
    const QVariantList axisValues = values.value(QStringLiteral("axis_monitor")).toList();
    for (const QVariant &axis : axisValues) {
        if (!axis.toString().trimmed().isEmpty()) axes.append(axis.toString().trimmed());
    }
    if (axes.isEmpty()) {
        const OperationResult invalid = OperationResult::failure(
            ErrorCode::InvalidFormat,
            QStringLiteral("右侧控制演示参数缺少轴监视列表"));
        logResult(QStringLiteral("control-config"), invalid);
        return invalid;
    }

    m_weldingParameters = values;
    m_axisMonitorModel.setDisconnectedAxes(axes);
    m_configurationLoaded = true;
    emit configurationChanged();
    const OperationResult success = OperationResult::success();
    logResult(QStringLiteral("control-config"), success,
              QStringLiteral("已加载右侧控制演示参数"));
    return success;
}

OperationResult TaskExecutionController::loadSimulationModel(const QString &modelKey)
{
    if (!m_active) {
        return publishResult(
            QStringLiteral("load-simulation"),
            OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("任务页面未激活")));
    }
    if (canStop()) {
        return publishResult(
            QStringLiteral("load-simulation"),
            OperationResult::failure(ErrorCode::Busy,
                                     QStringLiteral("请先停止当前动作再切换仿真模型")));
    }
    const OperationResult result = m_simulation.requestModelLoad(modelKey);
    return publishResult(QStringLiteral("load-simulation"), result,
                         QStringLiteral("已请求加载仿真模型"));
}

OperationResult TaskExecutionController::resetSimulation()
{
    const OperationResult result = m_simulation.resetSimulation();
    if (result && isTerminal(m_stateMachine.state())) {
        m_stateMachine.apply(ExecutionEvent::Reset);
        m_mode = ExecutionMode::None;
    }
    return publishResult(QStringLiteral("reset-simulation"), result,
                         QStringLiteral("仿真已复位"));
}

OperationResult TaskExecutionController::applySimulationJointTargets(
    const QVector<double> &degrees)
{
    const OperationResult result = m_simulation.applyJointTargetsDegrees(degrees);
    return publishResult(QStringLiteral("simulation-joints"), result,
                         QStringLiteral("已应用仿真关节目标"));
}

OperationResult TaskExecutionController::prepareExecution(ExecutionMode mode)
{
    if (!m_active) {
        return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("任务页面未激活"));
    }
    if (m_stateMachine.state() == ExecutionState::Disconnected) {
        return OperationResult::failure(ErrorCode::NotConnected,
                                        QStringLiteral("执行通道已断连，请先恢复连接"));
    }
    if (isTerminal(m_stateMachine.state())) {
        const OperationResult resetResult = m_stateMachine.apply(ExecutionEvent::Reset);
        if (!resetResult) return resetResult;
    }
    if (m_stateMachine.state() != ExecutionState::Idle) {
        return OperationResult::failure(ErrorCode::Busy,
                                        QStringLiteral("已有动作正在执行，重复请求已忽略"));
    }
    const OperationResult result = m_stateMachine.apply(ExecutionEvent::Prepare);
    if (result) m_mode = mode;
    return result;
}

OperationResult TaskExecutionController::startRealTask()
{
    OperationResult result = prepareExecution(ExecutionMode::RealTask);
    if (!result) return publishResult(QStringLiteral("start-real-task"), result);
    m_stateMachine.apply(ExecutionEvent::Fail);
    return publishResult(
        QStringLiteral("start-real-task"),
        OperationResult::failure(ErrorCode::NotIntegrated,
                                 QStringLiteral("真实任务执行后端未接入，未发送机器人或焊机命令")));
}

OperationResult TaskExecutionController::startSimulationPreview()
{
    OperationResult result = prepareExecution(ExecutionMode::SimulationPreview);
    if (!result) return publishResult(QStringLiteral("start-simulation"), result);
    m_issuingSimulationCommand = true;
    result = m_simulation.resumeSimulation();
    m_issuingSimulationCommand = false;
    if (!result) {
        m_stateMachine.apply(ExecutionEvent::Fail);
        return publishResult(QStringLiteral("start-simulation"), result);
    }
    result = m_stateMachine.apply(ExecutionEvent::Start);
    if (!result) return publishResult(QStringLiteral("start-simulation"), result);
    m_executionStatusText = QStringLiteral("仿真预览运行中");
    return publishResult(QStringLiteral("start-simulation"), result,
                         m_executionStatusText);
}

OperationResult TaskExecutionController::startDemoTask(int durationMs, int timeoutMs)
{
    if (durationMs <= 0 || timeoutMs <= 0) {
        return publishResult(
            QStringLiteral("start-demo"),
            OperationResult::failure(ErrorCode::InvalidArgument,
                                     QStringLiteral("演示动作时长和超时必须大于 0")));
    }
    OperationResult result = prepareExecution(ExecutionMode::Demo);
    if (!result) return publishResult(QStringLiteral("start-demo"), result);
    result = m_stateMachine.apply(ExecutionEvent::Start);
    if (!result) return publishResult(QStringLiteral("start-demo"), result);
    m_demoRemainingMs = durationMs;
    m_executionTimeoutRemainingMs = timeoutMs;
    m_demoElapsed.restart();
    m_executionElapsed.restart();
    m_demoCompletionTimer.start(m_demoRemainingMs);
    m_executionTimeoutTimer.start(m_executionTimeoutRemainingMs);
    m_executionStatusText = QStringLiteral("演示动作运行中");
    return publishResult(QStringLiteral("start-demo"), result, m_executionStatusText);
}

void TaskExecutionController::finishDemoTask()
{
    if (m_mode != ExecutionMode::Demo
        || m_stateMachine.state() != ExecutionState::Running) return;
    m_executionTimeoutTimer.stop();
    const OperationResult result = m_stateMachine.apply(ExecutionEvent::Finish);
    m_executionStatusText = QStringLiteral("演示动作已完成");
    publishResult(QStringLiteral("demo-finished"), result, m_executionStatusText);
}

void TaskExecutionController::executionTimedOut()
{
    if (m_stateMachine.state() != ExecutionState::Running
        && m_stateMachine.state() != ExecutionState::Paused
        && m_stateMachine.state() != ExecutionState::Preparing) return;
    m_demoCompletionTimer.stop();
    m_stateMachine.apply(ExecutionEvent::Fail);
    publishResult(QStringLiteral("execution-timeout"),
                  OperationResult::failure(ErrorCode::Timeout,
                                           QStringLiteral("动作执行超时")));
}

void TaskExecutionController::pauseDemoTimers()
{
    if (m_mode != ExecutionMode::Demo) return;
    if (m_demoCompletionTimer.isActive()) {
        m_demoRemainingMs = qMax(1, m_demoRemainingMs
                                    - static_cast<int>(m_demoElapsed.elapsed()));
        m_demoCompletionTimer.stop();
    }
    if (m_executionTimeoutTimer.isActive()) {
        m_executionTimeoutRemainingMs = qMax(
            1, m_executionTimeoutRemainingMs
                   - static_cast<int>(m_executionElapsed.elapsed()));
        m_executionTimeoutTimer.stop();
    }
}

void TaskExecutionController::resumeDemoTimers()
{
    if (m_mode != ExecutionMode::Demo) return;
    m_demoElapsed.restart();
    m_executionElapsed.restart();
    m_demoCompletionTimer.start(m_demoRemainingMs);
    m_executionTimeoutTimer.start(m_executionTimeoutRemainingMs);
}

OperationResult TaskExecutionController::pauseExecution()
{
    if (m_stateMachine.state() != ExecutionState::Running) {
        return publishResult(
            QStringLiteral("pause"),
            OperationResult::failure(ErrorCode::InvalidArgument,
                                     QStringLiteral("当前动作不可暂停")));
    }
    OperationResult result = OperationResult::success();
    if (m_mode == ExecutionMode::SimulationPreview) {
        m_issuingSimulationCommand = true;
        result = m_simulation.pauseSimulation();
        m_issuingSimulationCommand = false;
        if (!result) return publishResult(QStringLiteral("pause"), result);
    }
    pauseDemoTimers();
    result = m_stateMachine.apply(ExecutionEvent::Pause);
    if (result) m_executionStatusText = QStringLiteral("任务已暂停");
    return publishResult(QStringLiteral("pause"), result, m_executionStatusText);
}

OperationResult TaskExecutionController::resumeExecution()
{
    if (m_stateMachine.state() != ExecutionState::Paused) {
        return publishResult(
            QStringLiteral("resume"),
            OperationResult::failure(ErrorCode::InvalidArgument,
                                     QStringLiteral("当前动作不可继续")));
    }
    OperationResult result = OperationResult::success();
    if (m_mode == ExecutionMode::SimulationPreview) {
        m_issuingSimulationCommand = true;
        result = m_simulation.resumeSimulation();
        m_issuingSimulationCommand = false;
        if (!result) return publishResult(QStringLiteral("resume"), result);
    }
    resumeDemoTimers();
    result = m_stateMachine.apply(ExecutionEvent::Resume);
    if (result) m_executionStatusText = m_mode == ExecutionMode::Demo
        ? QStringLiteral("演示动作继续执行") : QStringLiteral("仿真预览继续执行");
    return publishResult(QStringLiteral("resume"), result, m_executionStatusText);
}

OperationResult TaskExecutionController::stopExecution()
{
    const ExecutionState state = m_stateMachine.state();
    if (state != ExecutionState::Running && state != ExecutionState::Paused
        && state != ExecutionState::Preparing) {
        return publishResult(
            QStringLiteral("stop"),
            OperationResult::failure(ErrorCode::InvalidArgument,
                                     QStringLiteral("当前没有可停止的动作")));
    }
    m_demoCompletionTimer.stop();
    m_executionTimeoutTimer.stop();
    OperationResult result = m_stateMachine.apply(ExecutionEvent::Cancel);
    if (!result) return publishResult(QStringLiteral("stop"), result);
    if (m_mode == ExecutionMode::SimulationPreview) {
        m_issuingSimulationCommand = true;
        const OperationResult pauseResult = m_simulation.pauseSimulation();
        m_issuingSimulationCommand = false;
        if (!pauseResult) {
            m_stateMachine.apply(ExecutionEvent::Fail);
            return publishResult(QStringLiteral("stop"), pauseResult);
        }
    }
    result = m_stateMachine.apply(ExecutionEvent::Finish);
    m_executionStatusText = QStringLiteral("任务已停止");
    return publishResult(QStringLiteral("stop"), result, m_executionStatusText);
}

OperationResult TaskExecutionController::notifyDisconnected()
{
    endJog(QStringLiteral("设备断连"));
    cancelCameraCapture(QStringLiteral("设备断连，采集已取消"));
    m_demoCompletionTimer.stop();
    m_executionTimeoutTimer.stop();
    const OperationResult result = m_stateMachine.apply(ExecutionEvent::Disconnect);
    if (result) m_executionStatusText = QStringLiteral("执行通道已断连");
    return publishResult(QStringLiteral("disconnect"), result, m_executionStatusText);
}

OperationResult TaskExecutionController::reconnect()
{
    const OperationResult result = m_stateMachine.apply(ExecutionEvent::Reconnect);
    if (result) {
        m_mode = ExecutionMode::None;
        m_executionStatusText = QStringLiteral("等待任务");
    }
    return publishResult(QStringLiteral("reconnect"), result, m_executionStatusText);
}

void TaskExecutionController::setCameraCaptureOperation(CaptureOperation operation)
{
    if (m_captureHandle) return;
    m_captureOperation = std::move(operation);
    setCaptureState(m_captureOperation ? CaptureState::Idle : CaptureState::Unavailable,
                    m_captureOperation ? QStringLiteral("相机可采集")
                                       : QStringLiteral("相机后端未接入"));
}

OperationResult TaskExecutionController::capturePointCloud(bool overlayAfterCapture,
                                                           int timeoutMs)
{
    if (!m_active) {
        return publishResult(
            QStringLiteral("capture"),
            OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("任务页面未激活")));
    }
    if (!m_captureOperation) {
        return publishResult(
            QStringLiteral("capture"),
            OperationResult::failure(ErrorCode::NotIntegrated,
                                     QStringLiteral("相机采集后端未接入")));
    }
    if (m_captureHandle || m_captureState == CaptureState::Capturing) {
        return publishResult(
            QStringLiteral("capture"),
            OperationResult::failure(ErrorCode::Busy,
                                     QStringLiteral("相机正在采集，重复请求已忽略")));
    }
    if (timeoutMs <= 0) {
        return publishResult(
            QStringLiteral("capture"),
            OperationResult::failure(ErrorCode::InvalidArgument,
                                     QStringLiteral("采集超时必须大于 0")));
    }
    m_overlayAfterCapture = overlayAfterCapture;
    m_captureDidTimeOut = false;
    m_captureCancelReason.clear();
    const quint64 generation = ++m_captureGeneration;
    setCaptureState(CaptureState::Capturing, QStringLiteral("采集中…"));
    m_captureHandle = m_captureExecutor.submit(QStringLiteral("task-camera-capture"),
                                               m_captureOperation);
    connect(m_captureHandle, &TaskHandle::finished, this,
            [this, generation](const OperationResult &result) {
                finishCapture(generation, result);
            });
    m_captureTimeoutTimer.start(timeoutMs);
    return publishResult(QStringLiteral("capture"), OperationResult::success(),
                         QStringLiteral("相机采集已开始"));
}

void TaskExecutionController::captureTimedOut()
{
    if (!m_captureHandle) return;
    m_captureDidTimeOut = true;
    m_captureHandle->cancel();
    m_captureStatusText = QStringLiteral("采集超时，正在取消…");
    emit presentationChanged();
}

void TaskExecutionController::finishCapture(quint64 generation,
                                            const OperationResult &result)
{
    if (generation != m_captureGeneration) return;
    m_captureTimeoutTimer.stop();
    m_captureHandle = nullptr;
    OperationResult presented = result;
    if (m_captureDidTimeOut) {
        presented = OperationResult::failure(ErrorCode::Timeout,
                                             QStringLiteral("相机采集超时"));
    } else if (result.code == ErrorCode::Cancelled
               && !m_captureCancelReason.isEmpty()) {
        presented.message = m_captureCancelReason;
    }
    if (presented) {
        setCaptureState(m_overlayAfterCapture ? CaptureState::OverlayVisible
                                              : CaptureState::Ready,
                        m_overlayAfterCapture ? QStringLiteral("采集完成，点云已叠加")
                                              : QStringLiteral("采集完成"));
        emit captureOverlayChanged(m_overlayAfterCapture);
    } else if (presented.code == ErrorCode::Cancelled) {
        setCaptureState(CaptureState::Idle, presented.message);
    } else {
        setCaptureState(CaptureState::Failed, presented.message);
    }
    publishResult(QStringLiteral("capture-finished"), presented,
                  m_captureStatusText);
}

OperationResult TaskExecutionController::openCaptureResult()
{
    if (!canOpenCaptureResult()) {
        return publishResult(
            QStringLiteral("open-capture"),
            OperationResult::failure(ErrorCode::NotFound,
                                     QStringLiteral("暂无采集结果")));
    }
    emit captureResultRequested();
    return publishResult(
        QStringLiteral("open-capture"),
        OperationResult::failure(ErrorCode::NotIntegrated,
                                 QStringLiteral("采集结果查看器尚未接入")));
}

OperationResult TaskExecutionController::setCaptureOverlayVisible(bool visible)
{
    if (visible) {
        if (m_captureState != CaptureState::Ready) {
            return publishResult(
                QStringLiteral("show-overlay"),
                OperationResult::failure(ErrorCode::InvalidArgument,
                                         QStringLiteral("没有可叠加的采集结果")));
        }
        setCaptureState(CaptureState::OverlayVisible,
                        QStringLiteral("采集点云已叠加"));
    } else {
        if (m_captureState != CaptureState::OverlayVisible) {
            return publishResult(
                QStringLiteral("clear-overlay"),
                OperationResult::failure(ErrorCode::InvalidArgument,
                                         QStringLiteral("当前没有点云叠加")));
        }
        setCaptureState(CaptureState::Ready, QStringLiteral("采集点云叠加已清除"));
    }
    emit captureOverlayChanged(visible);
    return publishResult(visible ? QStringLiteral("show-overlay")
                                 : QStringLiteral("clear-overlay"),
                         OperationResult::success(), m_captureStatusText);
}

void TaskExecutionController::cancelCameraCapture(const QString &reason)
{
    if (!m_captureHandle) return;
    m_captureCancelReason = reason.trimmed().isEmpty()
        ? QStringLiteral("相机采集已取消") : reason;
    m_captureHandle->cancel();
    m_captureTimeoutTimer.stop();
    m_captureStatusText = QStringLiteral("正在取消采集…");
    m_logService.append(LogLevel::Warning, m_captureCancelReason,
                        QStringLiteral("task-execution"));
    emit presentationChanged();
}

void TaskExecutionController::setCaptureState(CaptureState state,
                                              const QString &statusText)
{
    m_captureState = state;
    m_captureStatusText = statusText;
    emit presentationChanged();
}

void TaskExecutionController::setJogOperations(JogStartOperation startOperation,
                                               JogStopOperation stopOperation)
{
    if (!m_activeJogAxis.isEmpty()) return;
    m_jogStartOperation = std::move(startOperation);
    m_jogStopOperation = std::move(stopOperation);
    emit presentationChanged();
}

OperationResult TaskExecutionController::beginJog(const QString &axis, int direction)
{
    if (!m_active) {
        return publishResult(
            QStringLiteral("jog-start"),
            OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("任务页面未激活")));
    }
    if (!jogAvailable()) {
        return publishResult(
            QStringLiteral("jog-start"),
            OperationResult::failure(ErrorCode::NotIntegrated,
                                     QStringLiteral("真实机器人点动后端未接入")));
    }
    if (!m_activeJogAxis.isEmpty()) {
        return publishResult(
            QStringLiteral("jog-start"),
            OperationResult::failure(ErrorCode::Busy,
                                     QStringLiteral("已有轴处于持续点动状态")));
    }
    if (axis.trimmed().isEmpty() || (direction != -1 && direction != 1)) {
        return publishResult(
            QStringLiteral("jog-start"),
            OperationResult::failure(ErrorCode::InvalidArgument,
                                     QStringLiteral("点动轴或方向无效")));
    }
    const OperationResult result = m_jogStartOperation(axis, direction);
    if (result) {
        m_activeJogAxis = axis;
        m_activeJogDirection = direction;
        emit presentationChanged();
    }
    return publishResult(QStringLiteral("jog-start"), result,
                         QStringLiteral("点动开始：%1 %2")
                             .arg(axis, direction < 0 ? QStringLiteral("-")
                                                     : QStringLiteral("+")));
}

OperationResult TaskExecutionController::endJog(const QString &reason)
{
    if (m_activeJogAxis.isEmpty()) return OperationResult::success();
    const QString axis = m_activeJogAxis;
    m_activeJogAxis.clear();
    m_activeJogDirection = 0;
    const OperationResult result = m_jogStopOperation
        ? m_jogStopOperation()
        : OperationResult::failure(ErrorCode::NotIntegrated,
                                   QStringLiteral("点动停止后端未接入"));
    emit presentationChanged();
    return publishResult(
        QStringLiteral("jog-stop"), result,
        reason.trimmed().isEmpty()
            ? QStringLiteral("点动已停止：%1").arg(axis)
            : QStringLiteral("点动已停止：%1（%2）").arg(axis, reason));
}

void TaskExecutionController::emergencyStop()
{
    endJog(QStringLiteral("停止按钮"));
    cancelCameraCapture(QStringLiteral("停止按钮触发，采集已取消"));
    if (canStop()) stopExecution();
}

bool TaskExecutionController::canStartSimulation() const noexcept
{
    if (!m_active || m_stateMachine.state() == ExecutionState::Disconnected
        || m_stateMachine.state() == ExecutionState::Preparing
        || m_stateMachine.state() == ExecutionState::Running
        || m_stateMachine.state() == ExecutionState::Paused
        || m_stateMachine.state() == ExecutionState::Cancelling) return false;
    const SimulationController::State state = m_simulation.state();
    return state == SimulationController::State::OfflineReady
        || state == SimulationController::State::Paused
        || state == SimulationController::State::Running;
}

bool TaskExecutionController::canPause() const noexcept
{
    return m_active && m_stateMachine.state() == ExecutionState::Running;
}

bool TaskExecutionController::canResume() const noexcept
{
    return m_active && m_stateMachine.state() == ExecutionState::Paused;
}

bool TaskExecutionController::canStop() const noexcept
{
    const ExecutionState state = m_stateMachine.state();
    return m_active && (state == ExecutionState::Preparing
                        || state == ExecutionState::Running
                        || state == ExecutionState::Paused);
}

bool TaskExecutionController::canCapture() const noexcept
{
    return m_active && static_cast<bool>(m_captureOperation) && !m_captureHandle
        && m_captureState != CaptureState::Capturing;
}

bool TaskExecutionController::canOpenCaptureResult() const noexcept
{
    return m_captureState == CaptureState::Ready
        || m_captureState == CaptureState::OverlayVisible;
}

bool TaskExecutionController::canClearCaptureOverlay() const noexcept
{
    return m_captureState == CaptureState::OverlayVisible;
}

bool TaskExecutionController::jogAvailable() const noexcept
{
    return m_active && static_cast<bool>(m_jogStartOperation)
        && static_cast<bool>(m_jogStopOperation);
}

QString TaskExecutionController::executionModeText() const
{
    switch (m_mode) {
    case ExecutionMode::None: return QStringLiteral("无执行动作");
    case ExecutionMode::RealTask: return QStringLiteral("真实任务（未接入）");
    case ExecutionMode::SimulationPreview: return QStringLiteral("离线仿真预览");
    case ExecutionMode::Demo: return QStringLiteral("演示动作");
    }
    return QStringLiteral("未知动作");
}

void TaskExecutionController::synchronizeSimulationState()
{
    if (m_issuingSimulationCommand || !m_active) return;

    const SimulationController::State simulationState = m_simulation.state();
    const ExecutionState executionState = m_stateMachine.state();
    OperationResult result = OperationResult::success();
    QString status;
    if ((simulationState == SimulationController::State::Paused
         || simulationState == SimulationController::State::OfflineReady)
        && m_mode == ExecutionMode::SimulationPreview
        && executionState == ExecutionState::Running) {
        result = m_stateMachine.apply(ExecutionEvent::Pause);
        status = QStringLiteral("仿真预览已暂停");
    } else if (simulationState == SimulationController::State::Running
               && m_mode == ExecutionMode::SimulationPreview
               && executionState == ExecutionState::Paused) {
        result = m_stateMachine.apply(ExecutionEvent::Resume);
        status = QStringLiteral("仿真预览继续执行");
    } else if (simulationState == SimulationController::State::Running
               && (m_mode == ExecutionMode::None
                   || m_mode == ExecutionMode::SimulationPreview)
               && (executionState == ExecutionState::Idle
                   || isTerminal(executionState))) {
        result = prepareExecution(ExecutionMode::SimulationPreview);
        if (result) result = m_stateMachine.apply(ExecutionEvent::Start);
        status = QStringLiteral("仿真预览运行中");
    } else if (simulationState == SimulationController::State::Error
               && m_mode == ExecutionMode::SimulationPreview
               && (executionState == ExecutionState::Preparing
                   || executionState == ExecutionState::Running
                   || executionState == ExecutionState::Paused)) {
        result = m_stateMachine.apply(ExecutionEvent::Fail);
        status = m_simulation.lastError().trimmed().isEmpty()
            ? QStringLiteral("仿真预览失败") : m_simulation.lastError();
    } else {
        return;
    }
    if (result) {
        m_executionStatusText = status;
        logResult(QStringLiteral("simulation-state-sync"), result, status);
    } else {
        logResult(QStringLiteral("simulation-state-sync"), result);
    }
}

OperationResult TaskExecutionController::publishResult(const QString &action,
                                                       const OperationResult &result,
                                                       const QString &successText)
{
    m_lastResult = result;
    const bool capturePresentation = action.startsWith(QStringLiteral("capture"))
        || action == QStringLiteral("open-capture")
        || action.endsWith(QStringLiteral("overlay"));
    if (!capturePresentation) {
        if (!result) {
            m_executionStatusText = result.message;
        } else if (!successText.trimmed().isEmpty()) {
            m_executionStatusText = successText;
        }
    }
    logResult(action, result, successText);
    emit actionFinished(action, result);
    emit presentationChanged();
    return result;
}

void TaskExecutionController::logResult(const QString &action,
                                        const OperationResult &result,
                                        const QString &successText)
{
    const QString message = result
        ? (!successText.trimmed().isEmpty() ? successText
                                           : QStringLiteral("动作完成：%1").arg(action))
        : QStringLiteral("%1失败：%2").arg(action, result.message);
    m_logService.append(result ? LogLevel::Info
                               : (result.code == ErrorCode::NotIntegrated
                                      || result.code == ErrorCode::NotConnected
                                      || result.code == ErrorCode::Cancelled
                                      ? LogLevel::Warning : LogLevel::Error),
                        message, QStringLiteral("task-execution"));
}

} // namespace newvisi
