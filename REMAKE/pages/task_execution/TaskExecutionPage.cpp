#include "pages/task_execution/TaskExecutionPage.h"
#include "models/AppStatusModel.h"
#include "pages/task_execution/SimulationController.h"
#include "pages/task_execution/TaskExecutionController.h"
#include "pages/task_execution/WeldTaskSidebar.h"
#include "pages/task_execution/controls/RightControlSidebar.h"
#include "pages/task_execution/monitor/BottomMonitorPanel.h"
#include "pages/task_execution/overlays/SimulationOverlayModel.h"
#include "pages/task_execution/overlays/SimulationOverlays.h"
#include "rendering/SimulationViewport.h"
#include "services/AppLogService.h"
#include "services/RuntimeEventStore.h"
#include "ui_TaskExecutionPage.h"

#include <utility>

namespace newvisi {

TaskExecutionPage::TaskExecutionPage(QWidget *parent)
    : TaskExecutionPage(QStringLiteral(":/resources/demo/weld_tasks.json"), parent)
{
}

TaskExecutionPage::TaskExecutionPage(AppStatusModel &statusModel,
                                     AppLogService &logService,
                                     QWidget *parent)
    : TaskExecutionPage(QStringLiteral(":/resources/demo/weld_tasks.json"), {}, {},
                        &statusModel, &logService, nullptr, parent)
{
}

TaskExecutionPage::TaskExecutionPage(AppStatusModel &statusModel,
                                     AppLogService &logService,
                                     RuntimeEventStore &eventStore,
                                     QWidget *parent)
    : TaskExecutionPage(QStringLiteral(":/resources/demo/weld_tasks.json"), {}, {},
                        &statusModel, &logService, &eventStore, parent)
{
}

TaskExecutionPage::TaskExecutionPage(QString defaultTaskDatasetPath, QWidget *parent)
    : TaskExecutionPage(std::move(defaultTaskDatasetPath), {}, {}, nullptr, nullptr,
                        nullptr,
                        parent)
{
}

TaskExecutionPage::TaskExecutionPage(QString defaultTaskDatasetPath,
                                     QString simulationManifestPath,
                                     QDir simulationAssetRoot,
                                     QWidget *parent)
    : TaskExecutionPage(std::move(defaultTaskDatasetPath),
                        std::move(simulationManifestPath),
                        std::move(simulationAssetRoot), nullptr, nullptr, nullptr,
                        parent)
{
}

TaskExecutionPage::TaskExecutionPage(QString defaultTaskDatasetPath,
                                     QString simulationManifestPath,
                                     QDir simulationAssetRoot,
                                     AppStatusModel *statusModel,
                                     AppLogService *logService,
                                     RuntimeEventStore *eventStore,
                                     QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::TaskExecutionPage)
    , m_taskSidebar(nullptr)
    , m_simulationViewport(nullptr)
    , m_simulationController(nullptr)
    , m_overlayModel(nullptr)
    , m_overlays(nullptr)
    , m_bottomMonitor(nullptr)
    , m_taskExecutionController(nullptr)
    , m_rightControlSidebar(nullptr)
{
    ui->setupUi(this);
    m_taskSidebar = new WeldTaskSidebar(std::move(defaultTaskDatasetPath),
                                       ui->weldTaskSidebar);
    ui->weldTaskSidebar->layout()->addWidget(m_taskSidebar);
    m_simulationViewport = new SimulationViewport(ui->simulationViewportHost);
    ui->simulationViewportHost->layout()->addWidget(m_simulationViewport);
    if (simulationManifestPath.trimmed().isEmpty()) {
        m_simulationController = new SimulationController(*m_simulationViewport, this);
    } else {
        m_simulationController = new SimulationController(
            *m_simulationViewport, std::move(simulationManifestPath),
            std::move(simulationAssetRoot), this);
    }
    m_overlayModel = new SimulationOverlayModel(*m_simulationController,
                                                statusModel, this);
    m_overlays = new SimulationOverlays(*ui->simulationViewportHost,
                                        *m_overlayModel, this);
    if (logService && eventStore) {
        m_bottomMonitor = new BottomMonitorPanel(*logService, *eventStore,
                                                 ui->bottomMonitorPanel);
    } else if (logService) {
        m_bottomMonitor = new BottomMonitorPanel(*logService,
                                                 ui->bottomMonitorPanel);
    } else {
        m_bottomMonitor = new BottomMonitorPanel(ui->bottomMonitorPanel);
    }
    ui->bottomMonitorPanel->layout()->addWidget(m_bottomMonitor);

    AppLogService *effectiveLogService = &m_bottomMonitor->logService();
    m_taskExecutionController = new TaskExecutionController(
        *m_simulationController, *effectiveLogService, {}, this);
    m_rightControlSidebar = new RightControlSidebar(
        *m_taskExecutionController, *m_simulationController,
        ui->rightControlSidebar);
    ui->rightControlSidebar->layout()->addWidget(m_rightControlSidebar);
    if (effectiveLogService) {
        const auto appendLog = [effectiveLogService](const QString &message,
                                                     const QString &level) {
            LogLevel logLevel = LogLevel::Info;
            if (level.compare(QStringLiteral("WARN"), Qt::CaseInsensitive) == 0) {
                logLevel = LogLevel::Warning;
            } else if (level.compare(QStringLiteral("ERROR"), Qt::CaseInsensitive) == 0) {
                logLevel = LogLevel::Error;
            } else if (level.compare(QStringLiteral("DEBUG"), Qt::CaseInsensitive) == 0) {
                logLevel = LogLevel::Debug;
            }
            effectiveLogService->append(logLevel, message,
                                        QStringLiteral("simulation"));
        };
        connect(m_simulationController, &SimulationController::logMessage,
                this, appendLog);
        connect(m_overlayModel, &SimulationOverlayModel::logMessage,
                this, appendLog);
    }
}

TaskExecutionPage::~TaskExecutionPage()
{
    m_taskExecutionController->shutdown();
    m_simulationController->shutdown();
    m_simulationViewport->shutdown();
    delete ui;
}

OperationResult TaskExecutionPage::onPageActivated()
{
    m_active = true;
    if (!m_tasksLoaded) {
        const OperationResult result = m_taskSidebar->loadDefaultTasks();
        if (!result) {
            m_active = false;
            return result;
        }
        m_tasksLoaded = true;
    }
    const OperationResult simulationResult = m_simulationController->activate();
    Q_UNUSED(simulationResult)
    const OperationResult controlsResult = m_taskExecutionController->activate();
    if (!controlsResult) {
        m_simulationController->deactivate();
        m_active = false;
        return controlsResult;
    }
    m_overlayModel->setViewportActive(true);
    m_bottomMonitor->activate();
    return OperationResult::success();
}

void TaskExecutionPage::onPageDeactivated()
{
    m_bottomMonitor->deactivate();
    m_overlayModel->setViewportActive(false);
    m_taskExecutionController->deactivate();
    m_simulationController->deactivate();
    m_active = false;
}

OperationResult TaskExecutionPage::loadWorkpieceTasks(const QString &workpiecePath,
                                                      const QString &seamGroup)
{
    const OperationResult result = m_taskSidebar->loadWorkpieceTasks(
        workpiecePath, seamGroup);
    if (result) m_tasksLoaded = true;
    return result;
}

WeldTaskSidebar &TaskExecutionPage::taskSidebar() noexcept
{
    return *m_taskSidebar;
}

SimulationController &TaskExecutionPage::simulationController() noexcept
{
    return *m_simulationController;
}

SimulationViewport &TaskExecutionPage::simulationViewport() noexcept
{
    return *m_simulationViewport;
}

SimulationOverlayModel &TaskExecutionPage::overlayModel() noexcept
{
    return *m_overlayModel;
}

SimulationOverlays &TaskExecutionPage::overlays() noexcept
{
    return *m_overlays;
}

BottomMonitorPanel &TaskExecutionPage::bottomMonitor() noexcept
{
    return *m_bottomMonitor;
}

TaskExecutionController &TaskExecutionPage::taskExecutionController() noexcept
{
    return *m_taskExecutionController;
}

RightControlSidebar &TaskExecutionPage::rightControlSidebar() noexcept
{
    return *m_rightControlSidebar;
}

} // namespace newvisi
