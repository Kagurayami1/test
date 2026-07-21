#ifndef NEWVISI_WELDTASKSERVICE_H
#define NEWVISI_WELDTASKSERVICE_H

#include "models/OperationResult.h"
#include "models/WeldTaskData.h"

namespace newvisi {

class WeldTaskService
{
public:
    explicit WeldTaskService(
        QString defaultDatasetPath = QStringLiteral(":/resources/demo/weld_tasks.json"));

    OperationResult loadDefault(WeldTaskDataset &dataset) const;
    OperationResult loadForWorkpiece(const QString &workpiecePath,
                                     const QString &seamGroup,
                                     WeldTaskDataset &dataset) const;

private:
    OperationResult loadJsonDataset(const QString &path, WeldTaskDataset &dataset) const;

    QString m_defaultDatasetPath;
};

} // namespace newvisi

#endif // NEWVISI_WELDTASKSERVICE_H
