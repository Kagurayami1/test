#ifndef NEWVISI_WELDTASKDATA_H
#define NEWVISI_WELDTASKDATA_H

#include "models/DataSource.h"

#include <QString>
#include <QVector>

namespace newvisi {

struct WeldTaskRecord
{
    QString seamId;
    bool selected = false;
    QString executionStatus;
    QString processNumber;
};

struct WeldTaskDataset
{
    QString workpiece;
    QString seamGroup;
    QVector<WeldTaskRecord> tasks;
    DataSourceInfo source;
};

} // namespace newvisi

#endif // NEWVISI_WELDTASKDATA_H
