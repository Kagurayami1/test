#include "pages/task_execution/WeldTaskController.h"

#include "pages/task_execution/WeldTaskModel.h"

#include <utility>

namespace newvisi {

WeldTaskController::WeldTaskController(WeldTaskModel &model,
                                       QString defaultDatasetPath,
                                       QObject *parent)
    : QObject(parent)
    , m_model(model)
    , m_service(defaultDatasetPath.trimmed().isEmpty()
                    ? QStringLiteral(":/resources/demo/weld_tasks.json")
                    : std::move(defaultDatasetPath))
{
    connect(&m_model, &WeldTaskModel::summaryChanged,
            this, &WeldTaskController::presentationChanged);
}

OperationResult WeldTaskController::loadDefaultTasks()
{
    WeldTaskDataset dataset;
    const OperationResult result = m_service.loadDefault(dataset);
    const OperationResult presented = present(result, std::move(dataset));
    if (presented) {
        m_loadedFromWorkpiece = false;
        m_workpiecePath.clear();
        m_requestedSeamGroup.clear();
    }
    return presented;
}

OperationResult WeldTaskController::loadWorkpieceTasks(const QString &workpiecePath,
                                                       const QString &seamGroup)
{
    WeldTaskDataset dataset;
    const OperationResult result = m_service.loadForWorkpiece(
        workpiecePath, seamGroup, dataset);
    const OperationResult presented = present(result, std::move(dataset));
    if (presented) {
        m_loadedFromWorkpiece = true;
        m_workpiecePath = workpiecePath;
        m_requestedSeamGroup = seamGroup;
    }
    return presented;
}

OperationResult WeldTaskController::reloadTasks()
{
    return m_loadedFromWorkpiece
        ? loadWorkpieceTasks(m_workpiecePath, m_requestedSeamGroup)
        : loadDefaultTasks();
}

OperationResult WeldTaskController::present(const OperationResult &result,
                                            WeldTaskDataset dataset)
{
    if (!result) {
        emit loadFailed(result.message);
        return result;
    }
    m_dataset = std::move(dataset);
    m_hasDataset = true;
    m_model.replaceTasks(m_dataset.tasks);
    return result;
}

void WeldTaskController::selectRow(int row)
{
    m_model.setActiveRow(row);
}

void WeldTaskController::toggleAllTasksSelection()
{
    m_model.selectAll(!m_model.allSelected());
}

QString WeldTaskController::displayValue(const QString &value) const
{
    if (!m_hasDataset) return QStringLiteral("未加载");
    return m_dataset.source.isDemo()
        ? QStringLiteral("演示：%1").arg(value) : value;
}

QString WeldTaskController::workpieceText() const
{
    return displayValue(m_dataset.workpiece);
}

QString WeldTaskController::seamGroupText() const
{
    return displayValue(m_dataset.seamGroup);
}

QString WeldTaskController::selectedSummary() const
{
    return QStringLiteral("已选择: %1 / %2")
        .arg(m_model.selectedCount())
        .arg(m_model.rowCount());
}

QString WeldTaskController::selectedProgressText() const
{
    return QStringLiteral("任务进度: %1%").arg(m_model.selectedPercent());
}

QString WeldTaskController::selectionToggleText() const
{
    return m_model.allSelected()
        ? QStringLiteral("全部取消")
        : QStringLiteral("全选任务");
}

int WeldTaskController::selectedProgress() const
{
    return m_model.selectedPercent();
}

} // namespace newvisi
