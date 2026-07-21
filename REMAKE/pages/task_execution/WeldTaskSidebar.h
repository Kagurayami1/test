#ifndef NEWVISI_WELDTASKSIDEBAR_H
#define NEWVISI_WELDTASKSIDEBAR_H

#include "models/OperationResult.h"

#include <QWidget>

namespace Ui { class WeldTaskSidebar; }

namespace newvisi {

class WeldTaskController;
class WeldTaskModel;

class WeldTaskSidebar : public QWidget
{
    Q_OBJECT

public:
    explicit WeldTaskSidebar(QString defaultDatasetPath = {},
                             QWidget *parent = nullptr);
    ~WeldTaskSidebar() override;

    OperationResult loadDefaultTasks();
    OperationResult loadWorkpieceTasks(const QString &workpiecePath,
                                       const QString &seamGroup);

    WeldTaskModel &model() noexcept;
    QString workpieceText() const;
    QString seamGroupText() const;
    QString selectedSummary() const;
    int selectedProgress() const;

private:
    void updatePresentation();

    Ui::WeldTaskSidebar *ui;
    WeldTaskModel *m_model;
    WeldTaskController *m_controller;
};

} // namespace newvisi

#endif // NEWVISI_WELDTASKSIDEBAR_H
