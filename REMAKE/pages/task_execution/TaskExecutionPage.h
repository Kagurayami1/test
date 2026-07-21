#ifndef NEWVISI_TASKEXECUTIONPAGE_H
#define NEWVISI_TASKEXECUTIONPAGE_H

#include "shell/IPageLifecycle.h"

#include <QDir>
#include <QWidget>

namespace Ui { class TaskExecutionPage; }

namespace newvisi {

class WeldTaskSidebar;
class AppLogService;
class AppStatusModel;
class BottomMonitorPanel;
class RuntimeEventStore;
class RightControlSidebar;
class SimulationController;
class SimulationOverlayModel;
class SimulationOverlays;
class SimulationViewport;
class TaskExecutionController;

class TaskExecutionPage : public QWidget, public IPageLifecycle
{
    Q_OBJECT

public:
    explicit TaskExecutionPage(QWidget *parent = nullptr);
    TaskExecutionPage(AppStatusModel &statusModel,
                      AppLogService &logService,
                      QWidget *parent = nullptr);
    TaskExecutionPage(AppStatusModel &statusModel,
                      AppLogService &logService,
                      RuntimeEventStore &eventStore,
                      QWidget *parent = nullptr);
    TaskExecutionPage(QString defaultTaskDatasetPath, QWidget *parent);
    TaskExecutionPage(QString defaultTaskDatasetPath,
                      QString simulationManifestPath,
                      QDir simulationAssetRoot,
                      QWidget *parent);
    ~TaskExecutionPage() override;

    OperationResult onPageActivated() override;
    void onPageDeactivated() override;
    OperationResult loadWorkpieceTasks(const QString &workpiecePath,
                                       const QString &seamGroup);
    bool isPageActive() const noexcept { return m_active; }
    WeldTaskSidebar &taskSidebar() noexcept;
    SimulationController &simulationController() noexcept;
    SimulationViewport &simulationViewport() noexcept;
    SimulationOverlayModel &overlayModel() noexcept;
    SimulationOverlays &overlays() noexcept;
    BottomMonitorPanel &bottomMonitor() noexcept;
    TaskExecutionController &taskExecutionController() noexcept;
    RightControlSidebar &rightControlSidebar() noexcept;

private:
    TaskExecutionPage(QString defaultTaskDatasetPath,
                      QString simulationManifestPath,
                      QDir simulationAssetRoot,
                      AppStatusModel *statusModel,
                      AppLogService *logService,
                      RuntimeEventStore *eventStore,
                      QWidget *parent);

    Ui::TaskExecutionPage *ui;
    WeldTaskSidebar *m_taskSidebar;
    SimulationViewport *m_simulationViewport;
    SimulationController *m_simulationController;
    SimulationOverlayModel *m_overlayModel;
    SimulationOverlays *m_overlays;
    BottomMonitorPanel *m_bottomMonitor;
    TaskExecutionController *m_taskExecutionController;
    RightControlSidebar *m_rightControlSidebar;
    bool m_active = false;
    bool m_tasksLoaded = false;
};

} // namespace newvisi

#endif // NEWVISI_TASKEXECUTIONPAGE_H
