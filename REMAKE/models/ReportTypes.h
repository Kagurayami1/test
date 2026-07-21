#ifndef NEWVISI_REPORTTYPES_H
#define NEWVISI_REPORTTYPES_H

#include <QDate>
#include <QString>

namespace newvisi {

struct ProductionReportRecord
{
    QDate date;
    QString workpiece;
    int planned = 0;
    int completed = 0;
    int failed = 0;
    double durationMinutes = 0.0;
};

} // namespace newvisi

#endif // NEWVISI_REPORTTYPES_H
