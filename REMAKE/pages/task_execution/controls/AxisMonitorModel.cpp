#include "pages/task_execution/controls/AxisMonitorModel.h"

#include <QBrush>
#include <QtMath>

namespace newvisi {

AxisMonitorModel::AxisMonitorModel(QObject *parent)
    : QAbstractTableModel(parent)
{
}

int AxisMonitorModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : m_rows.size();
}

int AxisMonitorModel::columnCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : ColumnCount;
}

QVariant AxisMonitorModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_rows.size()) {
        return {};
    }
    const Row &row = m_rows.at(index.row());
    if (role == Qt::TextAlignmentRole) return Qt::AlignCenter;
    if (role == Qt::ForegroundRole) {
        return QBrush(m_hasLiveData ? QColor(QStringLiteral("#d4d4d4"))
                                    : QColor(QStringLiteral("#999999")));
    }
    if (role != Qt::DisplayRole) return {};
    switch (index.column()) {
    case AxisColumn: return row.axis;
    case CoordinateColumn: return row.coordinate;
    case SpeedColumn: return row.speed;
    default: return {};
    }
}

QVariant AxisMonitorModel::headerData(int section, Qt::Orientation orientation,
                                      int role) const
{
    if (orientation != Qt::Horizontal || role != Qt::DisplayRole) return {};
    switch (section) {
    case AxisColumn: return QStringLiteral("轴");
    case CoordinateColumn: return QStringLiteral("坐标");
    case SpeedColumn: return QStringLiteral("速度");
    default: return {};
    }
}

void AxisMonitorModel::setDisconnectedAxes(const QStringList &axes)
{
    beginResetModel();
    m_rows.clear();
    m_rows.reserve(axes.size());
    for (const QString &axis : axes) {
        m_rows.append({axis, QStringLiteral("--"), QStringLiteral("--")});
    }
    m_hasLiveData = false;
    endResetModel();
}

void AxisMonitorModel::applyTelemetry(const TelemetrySnapshot &snapshot)
{
    if (m_rows.isEmpty()) return;
    const QVariantList speeds = snapshot.fields.value(QStringLiteral("joint_speeds")).toList();
    for (int row = 0; row < m_rows.size(); ++row) {
        m_rows[row].coordinate = row < snapshot.jointsRadians.size()
            ? QStringLiteral("%1°").arg(qRadiansToDegrees(snapshot.jointsRadians.at(row)),
                                        0, 'f', 3)
            : QStringLiteral("--");
        m_rows[row].speed = row < speeds.size()
            ? QString::number(speeds.at(row).toDouble(), 'f', 3)
            : QStringLiteral("--");
    }
    m_hasLiveData = !snapshot.jointsRadians.isEmpty();
    emit dataChanged(index(0, 0), index(m_rows.size() - 1, ColumnCount - 1),
                     {Qt::DisplayRole, Qt::ForegroundRole});
}

} // namespace newvisi
