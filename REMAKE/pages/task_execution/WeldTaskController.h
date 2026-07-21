#ifndef NEWVISI_WELDTASKCONTROLLER_H
#define NEWVISI_WELDTASKCONTROLLER_H

#include "services/WeldTaskService.h"

#include <QObject>

namespace newvisi {

class WeldTaskModel;

class WeldTaskController : public QObject
{
    Q_OBJECT

public:
    explicit WeldTaskController(WeldTaskModel &model,
                                QString defaultDatasetPath = {},
                                QObject *parent = nullptr);

    OperationResult loadDefaultTasks();
    OperationResult loadWorkpieceTasks(const QString &workpiecePath,
                                       const QString &seamGroup);
    OperationResult reloadTasks();
    void selectRow(int row);
    void toggleAllTasksSelection();

    QString workpieceText() const;
    QString seamGroupText() const;
    QString selectedSummary() const;
    QString selectedProgressText() const;
    QString selectionToggleText() const;
    int selectedProgress() const;
    bool hasDataset() const noexcept { return m_hasDataset; }

signals:
    void presentationChanged();
    void loadFailed(QString message);

private:
    OperationResult present(const OperationResult &result,
                            WeldTaskDataset dataset);
    QString displayValue(const QString &value) const;

    WeldTaskModel &m_model;
    WeldTaskService m_service;
    WeldTaskDataset m_dataset;
    QString m_workpiecePath;
    QString m_requestedSeamGroup;
    bool m_loadedFromWorkpiece = false;
    bool m_hasDataset = false;
};

} // namespace newvisi

#endif // NEWVISI_WELDTASKCONTROLLER_H
