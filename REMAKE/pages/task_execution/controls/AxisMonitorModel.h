#ifndef NEWVISI_AXISMONITORMODEL_H
#define NEWVISI_AXISMONITORMODEL_H

#include "models/HardwareTypes.h"

#include <QAbstractTableModel>

namespace newvisi {

class AxisMonitorModel : public QAbstractTableModel
{
    Q_OBJECT

public:
    enum Column { AxisColumn = 0, CoordinateColumn, SpeedColumn, ColumnCount };

    explicit AxisMonitorModel(QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = {}) const override;
    int columnCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index, int role = Qt::DisplayRole) const override;
    QVariant headerData(int section, Qt::Orientation orientation,
                        int role = Qt::DisplayRole) const override;

    void setDisconnectedAxes(const QStringList &axes);
    void applyTelemetry(const TelemetrySnapshot &snapshot);
    bool hasLiveData() const noexcept { return m_hasLiveData; }

private:
    struct Row {
        QString axis;
        QString coordinate;
        QString speed;
    };

    QVector<Row> m_rows;
    bool m_hasLiveData = false;
};

} // namespace newvisi

#endif // NEWVISI_AXISMONITORMODEL_H
