#include "pages/task_execution/SimulationController.h"

#include "rendering/MuJoCoScene.h"
#include "rendering/MujocoRuntime.h"
#include "rendering/SimulationViewport.h"

#include <QCoreApplication>
#include <QFileInfo>
#include <QMutex>
#include <QMutexLocker>

#include <algorithm>
#include <cmath>
#include <utility>

namespace newvisi {
namespace {

constexpr int SimulationIntervalMilliseconds = 16;
constexpr int SimulationStepsPerTick = 4;
constexpr double TrajectorySegmentMilliseconds = 400.0;
constexpr double DegreesToRadians = 0.017453292519943295769;

} // namespace

struct SimulationController::PendingLoad
{
    QMutex mutex;
    SimulationModelInspection inspection;
    std::shared_ptr<MujocoRuntime> runtime;
    OperationResult runtimeResult = OperationResult::failure(
        ErrorCode::Busy, QStringLiteral("模型尚未加载"));
};

QString SimulationController::configuredManifestPath()
{
    const QString configured = qEnvironmentVariable("NEWVISI_SIMULATION_MANIFEST").trimmed();
    return configured.isEmpty()
               ? QStringLiteral(":/resources/demo/simulation_models.json")
               : QFileInfo(configured).absoluteFilePath();
}

QDir SimulationController::configuredAssetRoot()
{
    QString root = qEnvironmentVariable("NEWVISI_SIMULATION_ASSET_ROOT").trimmed();
    if (root.isEmpty()) {
        const QString legacyRoot = qEnvironmentVariable("NEWVISI_LEGACY_ROOT").trimmed();
        if (!legacyRoot.isEmpty()) root = QDir(legacyRoot).filePath(QStringLiteral("assets"));
    }
    if (root.isEmpty()) {
        root = QDir(QCoreApplication::applicationDirPath()).filePath(QStringLiteral("assets"));
    }
    return QDir(QFileInfo(root).absoluteFilePath());
}

SimulationController::SimulationController(SimulationViewport &viewport,
                                           QObject *parent)
    : SimulationController(viewport, configuredManifestPath(),
                           configuredAssetRoot(), parent)
{
}

SimulationController::SimulationController(SimulationViewport &viewport,
                                           QString manifestPath,
                                           QDir assetRoot,
                                           QObject *parent)
    : QObject(parent)
    , m_viewport(&viewport)
    , m_manifestPath(std::move(manifestPath))
    , m_assetRoot(std::move(assetRoot))
    , m_modelList(this)
    , m_loader(nullptr)
{
    qRegisterMetaType<State>();
    qRegisterMetaType<OperationResult>();
    m_simulationTimer.setInterval(SimulationIntervalMilliseconds);
    m_simulationTimer.setTimerType(Qt::PreciseTimer);
    connect(&m_simulationTimer, &QTimer::timeout,
            this, &SimulationController::simulationTick);
    connect(&viewport, &SimulationViewport::cameraOrientationChanged,
            this, &SimulationController::cameraOrientationChanged);
    connect(&viewport, &SimulationViewport::renderingError, this,
            [this](const QString &message) {
                emit logMessage(message, QStringLiteral("ERROR"));
            });
    connect(&viewport, &SimulationViewport::multisamplingConfigured, this,
            [this](int requestedSamples, int actualSamples) {
                if (requestedSamples == 0) {
                    emit logMessage(QStringLiteral("仿真视口 MSAA 已关闭"),
                                    QStringLiteral("INFO"));
                    return;
                }
                const QString message = QStringLiteral(
                    "仿真视口 MSAA：请求 %1x，实际 %2x")
                                            .arg(requestedSamples)
                                            .arg(actualSamples);
                emit logMessage(message,
                                actualSamples >= requestedSamples
                                    ? QStringLiteral("INFO")
                                    : QStringLiteral("WARN"));
            });
}

SimulationController::~SimulationController()
{
    shutdown();
}

SimulationViewport *SimulationController::viewport() const noexcept
{
    return m_viewport.data();
}

OperationResult SimulationController::loadModelCatalog()
{
    SimulationModelCatalog catalog;
    const OperationResult result = m_modelService.loadCatalog(
        m_manifestPath, m_assetRoot, catalog);
    if (!result) {
        setError(result.message);
        if (m_viewport) m_viewport->showMessage(result.message);
        return result;
    }
    m_catalog = std::move(catalog);
    m_modelList.setModels(m_catalog.models);
    m_catalogLoaded = true;
    if (m_catalog.models.isEmpty()) {
        const OperationResult empty = OperationResult::failure(
            ErrorCode::NotFound, QStringLiteral("仿真模型清单为空"));
        setError(empty.message);
        if (m_viewport) m_viewport->showMessage(empty.message);
        return empty;
    }
    return OperationResult::success({},
                                    {{QStringLiteral("count"), m_catalog.models.size()},
                                     {QStringLiteral("defaultModelKey"),
                                      m_catalog.defaultModelKey},
                                     {QStringLiteral("assetRoot"),
                                      m_assetRoot.absolutePath()}});
}

OperationResult SimulationController::activate()
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("仿真控制器已经关闭"));
    }
    m_active = true;
    if (m_viewport) m_viewport->setRenderingEnabled(true);
    if (!m_catalogLoaded) {
        const OperationResult result = loadModelCatalog();
        if (!result) return result;
    }
    if (m_state == State::Running && m_runtime && !m_simulationTimer.isActive()) {
        m_simulationTimer.start();
    }
    if (m_currentDescriptor.key.isEmpty() && !isLoading()) {
        QTimer::singleShot(0, this, [this] {
            if (m_active && !m_shutdown && m_currentDescriptor.key.isEmpty()
                && !isLoading()) {
                requestModelLoad(m_catalog.defaultModelKey);
            }
        });
    }
    return OperationResult::success();
}

void SimulationController::deactivate()
{
    m_active = false;
    m_simulationTimer.stop();
    cancelModelLoad();
    if (m_viewport) m_viewport->setRenderingEnabled(false);
}

void SimulationController::shutdown()
{
    if (m_shutdown) return;
    m_shutdown = true;
    m_active = false;
    m_simulationTimer.stop();
    cancelModelLoad();
    m_loader.shutdown(5000);
    m_loadHandle = nullptr;
    m_pendingLoad.reset();
    if (m_viewport) m_viewport->setRenderingEnabled(false);
    m_runtime.reset();
}

OperationResult SimulationController::requestModelLoad(const QString &modelKey)
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("仿真控制器已经关闭"));
    }
    if (!m_catalogLoaded) {
        const OperationResult result = loadModelCatalog();
        if (!result) return result;
    }
    const int row = m_modelList.indexOfKey(modelKey);
    const SimulationModelDescriptor *model = m_modelList.modelAt(row);
    if (!model) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("未知仿真模型：%1").arg(modelKey));
    }

    cancelModelLoad();
    const quint64 generation = ++m_loadGeneration;
    const SimulationModelDescriptor descriptor = *model;
    const auto pending = std::make_shared<PendingLoad>();
    m_pendingLoad = pending;
    m_stateBeforeLoad = m_state;
    setState(State::Loading);
    m_lastError.clear();
    emit loadingChanged(true);
    emit modelLoadStarted(descriptor.key);
    emit logMessage(QStringLiteral("正在加载仿真模型：%1").arg(descriptor.name),
                    QStringLiteral("INFO"));

    const SimulationModelService service;
    m_loadHandle = m_loader.submit(
        QStringLiteral("simulation-model:%1").arg(descriptor.key),
        [service, descriptor, pending](const CancellationToken &token) mutable {
            SimulationModelInspection inspection;
            OperationResult result = service.inspectModel(descriptor, inspection, token);
            if (!result) return result;
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled,
                                                QStringLiteral("模型加载已取消"));
            }
            auto runtime = std::make_shared<MujocoRuntime>();
            const OperationResult runtimeResult = runtime->openModel(descriptor.xmlPath);
            {
                QMutexLocker locker(&pending->mutex);
                pending->inspection = std::move(inspection);
                pending->runtimeResult = runtimeResult;
                if (runtimeResult) pending->runtime = std::move(runtime);
            }
            return runtimeResult;
        });
    TaskHandle *handle = m_loadHandle;
    connect(handle, &TaskHandle::finished, this,
            [this, generation, descriptor, pending, handle](const OperationResult &result) {
                handle->deleteLater();
                if (generation != m_loadGeneration || handle != m_loadHandle) {
                    QMutexLocker locker(&pending->mutex);
                    pending->runtime.reset();
                    pending->inspection = {};
                    return;
                }
                m_loadHandle = nullptr;
                emit loadingChanged(false);
                finishModelLoad(generation, descriptor.key, descriptor, pending, result);
            }, Qt::SingleShotConnection);
    return OperationResult::success(
        QStringLiteral("模型加载已提交"),
        {{QStringLiteral("modelKey"), descriptor.key},
         {QStringLiteral("requestGeneration"), QVariant::fromValue<qulonglong>(generation)}});
}

void SimulationController::cancelModelLoad()
{
    if (!m_loadHandle) return;
    ++m_loadGeneration;
    m_loadHandle->cancel();
    m_loadHandle = nullptr;
    m_pendingLoad.reset();
    emit loadingChanged(false);
    restoreStateAfterAbortedLoad();
    emit logMessage(QStringLiteral("已取消仿真模型加载"), QStringLiteral("INFO"));
}

void SimulationController::finishModelLoad(
    quint64 generation,
    const QString &modelKey,
    const SimulationModelDescriptor &descriptor,
    const std::shared_ptr<PendingLoad> &pending,
    const OperationResult &result)
{
    Q_UNUSED(generation)
    SimulationModelInspection inspection;
    std::shared_ptr<MujocoRuntime> runtime;
    OperationResult runtimeResult = result;
    {
        QMutexLocker locker(&pending->mutex);
        inspection = std::move(pending->inspection);
        runtime = std::move(pending->runtime);
        runtimeResult = pending->runtimeResult;
    }
    m_pendingLoad.reset();

    if (!result) {
        if (result.code == ErrorCode::Cancelled) {
            restoreStateAfterAbortedLoad();
            return;
        }
        if (result.code == ErrorCode::NotIntegrated && !m_runtime) {
            m_currentDescriptor = descriptor;
            m_currentInspection = inspection;
            if (m_viewport) {
                m_viewport->showOfflineModel(
                    descriptor, inspection,
                    QStringLiteral("离线预览：MuJoCo 运行库未接入\n%1")
                        .arg(result.message));
            }
            m_lastError = result.message;
            setState(State::OfflineReady);
            emit currentModelChanged(modelKey);
            emit modelLoadFailed(modelKey, result);
            emit logMessage(result.message, QStringLiteral("WARN"));
            return;
        }
        restoreStateAfterAbortedLoad();
        m_lastError = result.message;
        if (m_currentDescriptor.key.isEmpty()) {
            setState(State::Error);
            if (m_viewport) {
                m_viewport->showMessage(
                    QStringLiteral("模型加载失败：%1\n资产目录：%2")
                        .arg(result.message, m_assetRoot.absolutePath()));
            }
        }
        emit modelLoadFailed(modelKey, result);
        emit logMessage(QStringLiteral("模型加载失败：%1").arg(result.message),
                        QStringLiteral("ERROR"));
        return;
    }

    if (!runtime || !runtimeResult) {
        const OperationResult internal = OperationResult::failure(
            ErrorCode::InternalError, QStringLiteral("模型加载结果缺少 MuJoCo 运行时"));
        restoreStateAfterAbortedLoad();
        emit modelLoadFailed(modelKey, internal);
        return;
    }

    auto scene = std::make_unique<MuJoCoScene>();
    OperationResult sceneResult = scene->initialize(runtime);
    if (!sceneResult) {
        restoreStateAfterAbortedLoad();
        m_lastError = sceneResult.message;
        if (m_currentDescriptor.key.isEmpty()) {
            setState(State::Error);
            if (m_viewport) {
                m_viewport->showMessage(
                    QStringLiteral("仿真场景初始化失败：%1").arg(sceneResult.message));
            }
        }
        emit modelLoadFailed(modelKey, sceneResult);
        emit logMessage(sceneResult.message, QStringLiteral("ERROR"));
        return;
    }
    scene->resetCameraForModel(descriptor.key);
    if (!m_viewport) {
        const OperationResult unavailable = OperationResult::failure(
            ErrorCode::Cancelled, QStringLiteral("仿真视口已经销毁"));
        restoreStateAfterAbortedLoad();
        emit modelLoadFailed(modelKey, unavailable);
        return;
    }
    sceneResult = m_viewport->adoptScene(std::move(scene), descriptor);
    if (!sceneResult) {
        restoreStateAfterAbortedLoad();
        m_lastError = sceneResult.message;
        if (m_currentDescriptor.key.isEmpty()) {
            setState(State::Error);
            m_viewport->showMessage(
                QStringLiteral("仿真视口安装失败：%1").arg(sceneResult.message));
        }
        emit modelLoadFailed(modelKey, sceneResult);
        emit logMessage(sceneResult.message, QStringLiteral("ERROR"));
        return;
    }

    m_simulationTimer.stop();
    m_runtime = std::move(runtime);
    m_currentDescriptor = descriptor;
    m_currentInspection = inspection;
    m_trajectoryActive = false;
    m_trajectorySegment = 0;
    m_lastError.clear();
    setState(State::Paused);
    emit currentModelChanged(modelKey);
    emit modelLoadFinished(modelKey);
    emit logMessage(QStringLiteral("已加载仿真模型：%1").arg(descriptor.name),
                    QStringLiteral("INFO"));
    updateViewport();
}

void SimulationController::restoreStateAfterAbortedLoad()
{
    if (!m_currentDescriptor.key.isEmpty()) {
        setState(m_stateBeforeLoad == State::Loading ? State::Paused : m_stateBeforeLoad);
    } else {
        setState(State::Unloaded);
    }
}

OperationResult SimulationController::resetSimulation()
{
    if (!m_runtime) {
        return OperationResult::failure(ErrorCode::NotIntegrated,
                                        QStringLiteral("MuJoCo 模型尚未运行"));
    }
    const OperationResult result = m_runtime->reset();
    if (!result) {
        setError(result.message);
        return result;
    }
    m_simulationTimer.stop();
    m_trajectoryActive = false;
    m_trajectorySegment = 0;
    setState(State::Paused);
    updateViewport();
    emit logMessage(QStringLiteral("仿真已复位"), QStringLiteral("INFO"));
    return OperationResult::success();
}

OperationResult SimulationController::pauseSimulation()
{
    if (!m_runtime) {
        return OperationResult::failure(ErrorCode::NotIntegrated,
                                        QStringLiteral("MuJoCo 模型尚未运行"));
    }
    m_simulationTimer.stop();
    setState(State::Paused);
    emit logMessage(QStringLiteral("仿真暂停"), QStringLiteral("INFO"));
    return OperationResult::success();
}

OperationResult SimulationController::resumeSimulation()
{
    if (!m_runtime) {
        return OperationResult::failure(ErrorCode::NotIntegrated,
                                        QStringLiteral("MuJoCo 模型尚未运行"));
    }
    m_trajectoryActive = false;
    setState(State::Running);
    if (m_active) m_simulationTimer.start();
    emit logMessage(QStringLiteral("仿真继续"), QStringLiteral("INFO"));
    return OperationResult::success();
}

OperationResult SimulationController::currentJointPositions(
    QVector<double> &positions) const
{
    if (!m_runtime) {
        return OperationResult::failure(ErrorCode::NotIntegrated,
                                        QStringLiteral("MuJoCo 模型尚未运行"));
    }
    return m_runtime->jointPositions(m_currentDescriptor.qposOffset,
                                     m_currentDescriptor.jointCount,
                                     positions);
}

OperationResult SimulationController::applyJointTargetsRadians(
    const QVector<double> &radians)
{
    if (!m_runtime) {
        return OperationResult::failure(ErrorCode::NotIntegrated,
                                        QStringLiteral("MuJoCo 模型尚未运行"));
    }
    if (radians.isEmpty() || radians.size() > m_currentDescriptor.jointCount) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("关节目标数量必须为 1 至 %1").arg(m_currentDescriptor.jointCount));
    }
    QVector<double> full;
    OperationResult result = currentJointPositions(full);
    if (!result) return result;
    for (int index = 0; index < radians.size(); ++index) full[index] = radians[index];
    result = m_runtime->setJointPositions(m_currentDescriptor.qposOffset, full);
    if (!result) return result;
    result = m_runtime->zeroJointVelocities(m_currentDescriptor.qvelOffset,
                                            full.size());
    if (!result) return result;
    if (m_currentDescriptor.positionActuators) {
        const OperationResult controlResult = m_runtime->setControlValues(0, full);
        if (!controlResult) return controlResult;
    }
    updateViewport();
    return OperationResult::success();
}

OperationResult SimulationController::applyJointTargetsDegrees(
    const QVector<double> &degrees)
{
    if (degrees.isEmpty() || degrees.size() > m_currentDescriptor.jointCount) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("关节目标数量必须为 1 至 %1").arg(m_currentDescriptor.jointCount));
    }
    QVector<double> radians;
    radians.reserve(degrees.size());
    for (int index = 0; index < degrees.size(); ++index) {
        if (!std::isfinite(degrees[index])) {
            return OperationResult::failure(ErrorCode::InvalidArgument,
                                            QStringLiteral("关节目标必须是有限数值"));
        }
        double value = degrees[index] * DegreesToRadians;
        if (index < m_currentInspection.joints.size()) {
            value = std::clamp(value,
                               m_currentInspection.joints[index].minimumRadians,
                               m_currentInspection.joints[index].maximumRadians);
        }
        radians.append(value);
    }
    const OperationResult result = applyJointTargetsRadians(radians);
    if (!result) return result;
    m_simulationTimer.stop();
    m_trajectoryActive = false;
    setState(State::Paused);
    emit logMessage(QStringLiteral("已应用仿真关节目标并暂停"),
                    QStringLiteral("INFO"));
    return OperationResult::success();
}

OperationResult SimulationController::setGenericTrajectory(
    const QVector<QVector<double>> &waypoints)
{
    if (waypoints.size() < 2) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("通用轨迹至少需要两个关节路点"));
    }
    const int expected = m_currentDescriptor.jointCount;
    if (expected <= 0) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("尚未选择有效仿真模型"));
    }
    for (int row = 0; row < waypoints.size(); ++row) {
        if (waypoints[row].size() != expected) {
            return OperationResult::failure(
                ErrorCode::InvalidArgument,
                QStringLiteral("轨迹路点 %1 应包含 %2 个关节值")
                    .arg(row).arg(expected));
        }
        for (double value : waypoints[row]) {
            if (!std::isfinite(value)) {
                return OperationResult::failure(
                    ErrorCode::InvalidArgument,
                    QStringLiteral("通用轨迹包含非有限关节值"));
            }
        }
    }
    m_trajectory = waypoints;
    m_trajectoryActive = false;
    m_trajectorySegment = 0;
    return OperationResult::success({},
                                    {{QStringLiteral("waypoints"), waypoints.size()}});
}

OperationResult SimulationController::startGenericTrajectoryPreview()
{
    if (!m_runtime) {
        return OperationResult::failure(ErrorCode::NotIntegrated,
                                        QStringLiteral("MuJoCo 模型尚未运行"));
    }
    if (m_trajectory.size() < 2) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("尚未设置通用轨迹"));
    }
    OperationResult result = applyJointTargetsRadians(m_trajectory.first());
    if (!result) return result;
    m_trajectorySegment = 0;
    m_trajectoryActive = true;
    m_trajectoryClock.restart();
    setState(State::Running);
    if (m_active) m_simulationTimer.start();
    emit logMessage(QStringLiteral("通用轨迹预览已开始"),
                    QStringLiteral("INFO"));
    return OperationResult::success();
}

void SimulationController::clearGenericTrajectory()
{
    m_trajectory.clear();
    m_trajectoryActive = false;
    m_trajectorySegment = 0;
    if (m_state == State::Running) pauseSimulation();
}

void SimulationController::simulationTick()
{
    if (!m_active || !m_runtime || m_state != State::Running) return;
    OperationResult result;
    if (m_trajectoryActive) {
        const int targetIndex = m_trajectorySegment + 1;
        if (targetIndex >= m_trajectory.size()) {
            m_trajectoryActive = false;
            m_simulationTimer.stop();
            setState(State::Paused);
            emit logMessage(QStringLiteral("通用轨迹预览已完成"),
                            QStringLiteral("INFO"));
            return;
        }
        const double raw = m_trajectoryClock.elapsed() / TrajectorySegmentMilliseconds;
        const double t = std::clamp(raw, 0.0, 1.0);
        const double smooth = t * t * (3.0 - 2.0 * t);
        QVector<double> target;
        target.reserve(m_currentDescriptor.jointCount);
        const QVector<double> &from = m_trajectory[m_trajectorySegment];
        const QVector<double> &to = m_trajectory[targetIndex];
        for (int index = 0; index < from.size(); ++index) {
            target.append(from[index] + (to[index] - from[index]) * smooth);
        }
        result = applyJointTargetsRadians(target);
        if (result && raw >= 1.0) {
            ++m_trajectorySegment;
            m_trajectoryClock.restart();
        }
    } else {
        result = m_runtime->step(SimulationStepsPerTick);
        if (result) updateViewport();
    }
    if (!result) {
        m_simulationTimer.stop();
        m_trajectoryActive = false;
        setError(result.message);
        emit logMessage(result.message, QStringLiteral("ERROR"));
    }
}

void SimulationController::setCameraOrientation(double azimuthDegrees,
                                                double elevationDegrees)
{
    if (!m_viewport) return;
    m_viewport->setCameraOrientation(azimuthDegrees, elevationDegrees);
}

void SimulationController::updateViewport()
{
    if (m_viewport && m_active) m_viewport->update();
}

void SimulationController::setState(State state)
{
    if (m_state == state) return;
    m_state = state;
    emit stateChanged(state);
}

void SimulationController::setError(const QString &message)
{
    m_lastError = message;
    setState(State::Error);
}

} // namespace newvisi
