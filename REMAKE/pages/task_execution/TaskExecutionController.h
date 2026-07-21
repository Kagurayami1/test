#ifndef NEWVISI_TASKEXECUTIONCONTROLLER_H
#define NEWVISI_TASKEXECUTIONCONTROLLER_H

#include "models/ExecutionTypes.h"
#include "models/OperationResult.h"
#include "pages/task_execution/controls/AxisMonitorModel.h"
#include "services/ExecutionStateMachine.h"
#include "services/StorageServices.h"
#include "services/TaskExecutor.h"

#include <QElapsedTimer>
#include <QObject>
#include <QTimer>
#include <functional>

namespace newvisi {

class AppLogService;
class SimulationController;

class TaskExecutionController : public QObject
{
    Q_OBJECT

public:
    enum class ExecutionMode { None, RealTask, SimulationPreview, Demo };
    Q_ENUM(ExecutionMode)
    enum class CaptureState { Unavailable, Idle, Capturing, Ready, OverlayVisible, Failed };
    Q_ENUM(CaptureState)

    using CaptureOperation = TaskExecutor::TaskFunction;
    using JogStartOperation = std::function<OperationResult(const QString &, int)>;
    using JogStopOperation = std::function<OperationResult()>;

    explicit TaskExecutionController(SimulationController &simulation,
                                     AppLogService &logService,
                                     QString controlParametersPath = {},
                                     QObject *parent = nullptr);
    ~TaskExecutionController() override;

    OperationResult activate();
    void deactivate();
    void shutdown();

    OperationResult loadSimulationModel(const QString &modelKey);
    OperationResult resetSimulation();
    OperationResult applySimulationJointTargets(const QVector<double> &degrees);

    OperationResult startRealTask();
    OperationResult startSimulationPreview();
    OperationResult startDemoTask(int durationMs = 250, int timeoutMs = 2000);
    OperationResult pauseExecution();
    OperationResult resumeExecution();
    OperationResult stopExecution();
    OperationResult notifyDisconnected();
    OperationResult reconnect();

    void setCameraCaptureOperation(CaptureOperation operation);
    OperationResult capturePointCloud(bool overlayAfterCapture, int timeoutMs = 3000);
    OperationResult openCaptureResult();
    OperationResult setCaptureOverlayVisible(bool visible);
    void cancelCameraCapture(const QString &reason = {});

    void setJogOperations(JogStartOperation startOperation,
                          JogStopOperation stopOperation);
    OperationResult beginJog(const QString &axis, int direction);
    OperationResult endJog(const QString &reason = {});
    void emergencyStop();

    ExecutionState executionState() const noexcept { return m_stateMachine.state(); }
    ExecutionMode executionMode() const noexcept { return m_mode; }
    CaptureState captureState() const noexcept { return m_captureState; }
    QString executionStatusText() const { return m_executionStatusText; }
    QString executionModeText() const;
    QString captureStatusText() const { return m_captureStatusText; }
    QString activeJogAxis() const { return m_activeJogAxis; }
    OperationResult lastResult() const { return m_lastResult; }
    QVariantMap weldingParameters() const { return m_weldingParameters; }
    AxisMonitorModel &axisMonitorModel() noexcept { return m_axisMonitorModel; }

    bool isActive() const noexcept { return m_active; }
    bool canStartRealTask() const noexcept { return false; }
    bool canStartSimulation() const noexcept;
    bool canPause() const noexcept;
    bool canResume() const noexcept;
    bool canStop() const noexcept;
    bool canCapture() const noexcept;
    bool canOpenCaptureResult() const noexcept;
    bool canClearCaptureOverlay() const noexcept;
    bool jogAvailable() const noexcept;

signals:
    void presentationChanged();
    void configurationChanged();
    void actionFinished(QString action, newvisi::OperationResult result);
    void captureResultRequested();
    void captureOverlayChanged(bool visible);

private:
    OperationResult loadControlConfiguration();
    OperationResult prepareExecution(ExecutionMode mode);
    void finishDemoTask();
    void executionTimedOut();
    void captureTimedOut();
    void finishCapture(quint64 generation, const OperationResult &result);
    void setCaptureState(CaptureState state, const QString &statusText);
    OperationResult publishResult(const QString &action,
                                  const OperationResult &result,
                                  const QString &successText = {});
    void logResult(const QString &action, const OperationResult &result,
                   const QString &successText = {});
    void pauseDemoTimers();
    void resumeDemoTimers();
    void synchronizeSimulationState();

    SimulationController &m_simulation;
    AppLogService &m_logService;
    ExecutionStateMachine m_stateMachine;
    JsonParameterStore m_parameterStore;
    AxisMonitorModel m_axisMonitorModel;
    TaskExecutor m_captureExecutor;
    CaptureOperation m_captureOperation;
    JogStartOperation m_jogStartOperation;
    JogStopOperation m_jogStopOperation;
    TaskHandle *m_captureHandle = nullptr;
    QTimer m_captureTimeoutTimer;
    QTimer m_demoCompletionTimer;
    QTimer m_executionTimeoutTimer;
    QElapsedTimer m_demoElapsed;
    QElapsedTimer m_executionElapsed;
    QVariantMap m_weldingParameters;
    ExecutionMode m_mode = ExecutionMode::None;
    CaptureState m_captureState = CaptureState::Unavailable;
    OperationResult m_lastResult;
    QString m_executionStatusText = QStringLiteral("等待任务");
    QString m_captureStatusText = QStringLiteral("相机后端未接入");
    QString m_activeJogAxis;
    QString m_captureCancelReason;
    int m_activeJogDirection = 0;
    int m_demoRemainingMs = 0;
    int m_executionTimeoutRemainingMs = 0;
    quint64 m_captureGeneration = 0;
    bool m_overlayAfterCapture = false;
    bool m_captureDidTimeOut = false;
    bool m_active = false;
    bool m_configurationLoaded = false;
    bool m_issuingSimulationCommand = false;
    bool m_shutdown = false;
};

} // namespace newvisi

Q_DECLARE_METATYPE(newvisi::TaskExecutionController::ExecutionMode)
Q_DECLARE_METATYPE(newvisi::TaskExecutionController::CaptureState)

#endif // NEWVISI_TASKEXECUTIONCONTROLLER_H
