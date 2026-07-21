#ifndef NEWVISI_SIMULATIONCONTROLLER_H
#define NEWVISI_SIMULATIONCONTROLLER_H

#include "models/OperationResult.h"
#include "pages/task_execution/SimulationModelListModel.h"
#include "rendering/SimulationModelService.h"
#include "services/TaskExecutor.h"

#include <QDir>
#include <QElapsedTimer>
#include <QObject>
#include <QPointer>
#include <QTimer>
#include <memory>

namespace newvisi {

class MujocoRuntime;
class SimulationViewport;

class SimulationController : public QObject
{
    Q_OBJECT

public:
    enum class State { Unloaded, Loading, OfflineReady, Paused, Running, Error };
    Q_ENUM(State)

    explicit SimulationController(SimulationViewport &viewport,
                                  QObject *parent = nullptr);
    SimulationController(SimulationViewport &viewport,
                         QString manifestPath,
                         QDir assetRoot,
                         QObject *parent = nullptr);
    ~SimulationController() override;

    OperationResult activate();
    void deactivate();
    void shutdown();

    OperationResult loadModelCatalog();
    OperationResult requestModelLoad(const QString &modelKey);
    void cancelModelLoad();

    OperationResult resetSimulation();
    OperationResult pauseSimulation();
    OperationResult resumeSimulation();
    OperationResult applyJointTargetsDegrees(const QVector<double> &degrees);
    OperationResult setGenericTrajectory(const QVector<QVector<double>> &waypoints);
    OperationResult startGenericTrajectoryPreview();
    void clearGenericTrajectory();
    void setCameraOrientation(double azimuthDegrees, double elevationDegrees);

    SimulationModelListModel &modelList() noexcept { return m_modelList; }
    const SimulationModelListModel &modelList() const noexcept { return m_modelList; }
    State state() const noexcept { return m_state; }
    bool isActive() const noexcept { return m_active; }
    bool isLoading() const noexcept { return m_loadHandle != nullptr; }
    QString currentModelKey() const { return m_currentDescriptor.key; }
    QString defaultModelKey() const { return m_catalog.defaultModelKey; }
    QString lastError() const { return m_lastError; }
    int trajectoryWaypointCount() const noexcept { return m_trajectory.size(); }
    bool isTrajectoryPreviewActive() const noexcept { return m_trajectoryActive; }
    SimulationViewport *viewport() const noexcept;

signals:
    void stateChanged(newvisi::SimulationController::State state);
    void loadingChanged(bool loading);
    void modelLoadStarted(QString modelKey);
    void modelLoadFinished(QString modelKey);
    void modelLoadFailed(QString modelKey, newvisi::OperationResult result);
    void currentModelChanged(QString modelKey);
    void cameraOrientationChanged(double azimuthDegrees, double elevationDegrees);
    void logMessage(QString message, QString level);

private slots:
    void simulationTick();

private:
    struct PendingLoad;

    static QString configuredManifestPath();
    static QDir configuredAssetRoot();
    void finishModelLoad(quint64 generation,
                         const QString &modelKey,
                         const SimulationModelDescriptor &descriptor,
                         const std::shared_ptr<PendingLoad> &pending,
                         const OperationResult &result);
    void setState(State state);
    void restoreStateAfterAbortedLoad();
    void setError(const QString &message);
    OperationResult currentJointPositions(QVector<double> &positions) const;
    OperationResult applyJointTargetsRadians(const QVector<double> &radians);
    void updateViewport();

    QPointer<SimulationViewport> m_viewport;
    QString m_manifestPath;
    QDir m_assetRoot;
    SimulationModelService m_modelService;
    SimulationModelCatalog m_catalog;
    SimulationModelListModel m_modelList;
    TaskExecutor m_loader;
    TaskHandle *m_loadHandle = nullptr;
    std::shared_ptr<PendingLoad> m_pendingLoad;
    std::shared_ptr<MujocoRuntime> m_runtime;
    SimulationModelDescriptor m_currentDescriptor;
    SimulationModelInspection m_currentInspection;
    QTimer m_simulationTimer;
    QElapsedTimer m_trajectoryClock;
    QVector<QVector<double>> m_trajectory;
    int m_trajectorySegment = 0;
    bool m_trajectoryActive = false;
    bool m_active = false;
    bool m_catalogLoaded = false;
    bool m_shutdown = false;
    State m_state = State::Unloaded;
    State m_stateBeforeLoad = State::Unloaded;
    quint64 m_loadGeneration = 0;
    QString m_lastError;
};

} // namespace newvisi

Q_DECLARE_METATYPE(newvisi::SimulationController::State)

#endif // NEWVISI_SIMULATIONCONTROLLER_H
