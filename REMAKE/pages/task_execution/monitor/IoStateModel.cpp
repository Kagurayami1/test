#include "pages/task_execution/monitor/IoStateModel.h"

#include <QColor>

#include <algorithm>

namespace newvisi {

IoStateModel::IoStateModel(QObject *parent)
    : QAbstractListModel(parent)
    , m_rows(rowsForSnapshot({}, ConnectionState::OfflineStub))
{
}

int IoStateModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : m_rows.size();
}

QVariant IoStateModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_rows.size()) {
        return {};
    }
    const Row &row = m_rows.at(index.row());
    const QString name = QStringLiteral("%1_%2")
        .arg(row.direction)
        .arg(row.channel, 2, 10, QLatin1Char('0'));
    const QString stateText = row.available
        ? (row.value ? QStringLiteral("ON") : QStringLiteral("OFF"))
        : QStringLiteral("--");
    switch (role) {
    case Qt::DisplayRole: return QStringLiteral("%1: %2").arg(name, stateText);
    case Qt::ForegroundRole:
    case ColorRole: return colorForRow(row);
    case NameRole: return name;
    case DirectionRole: return row.direction;
    case ChannelRole: return row.channel;
    case ValueRole: return row.value;
    case AvailableRole: return row.available;
    case StateTextRole: return stateText;
    default: return {};
    }
}

QHash<int, QByteArray> IoStateModel::roleNames() const
{
    return {{NameRole, "name"},
            {DirectionRole, "direction"},
            {ChannelRole, "channel"},
            {ValueRole, "value"},
            {AvailableRole, "available"},
            {StateTextRole, "stateText"},
            {ColorRole, "color"}};
}

void IoStateModel::applySnapshot(const IoSnapshot &snapshot,
                                 ConnectionState connectionState,
                                 const QString &detail)
{
    const QVector<Row> nextRows = rowsForSnapshot(snapshot, connectionState);
    const QString nextDetail = detail.trimmed();
    const bool summaryChanged = connectionState != m_connectionState
        || nextDetail != m_connectionDetail
        || !sameRows(nextRows, m_rows);
    if (!sameRows(nextRows, m_rows)) {
        m_rows = nextRows;
        emit dataChanged(index(0, 0), index(m_rows.size() - 1, 0));
    }
    m_connectionState = connectionState;
    m_connectionDetail = nextDetail;
    if (summaryChanged) emit connectionSummaryChanged();
}

QString IoStateModel::connectionSummary() const
{
    if (!m_connectionDetail.isEmpty()) return m_connectionDetail;
    switch (m_connectionState) {
    case ConnectionState::Connected: {
        const bool hasData = std::any_of(m_rows.cbegin(), m_rows.cend(),
                                         [](const Row &row) { return row.available; });
        return hasData ? QStringLiteral("已连接") : QStringLiteral("暂无数据");
    }
    case ConnectionState::Connecting: return QStringLiteral("连接中");
    case ConnectionState::Disconnected: return QStringLiteral("连接已断开");
    case ConnectionState::OfflineStub: return QStringLiteral("IO 后端未接入");
    case ConnectionState::Error: return QStringLiteral("IO 状态异常");
    }
    return QStringLiteral("IO 后端未接入");
}

bool IoStateModel::isConnected(ConnectionState state)
{
    return state == ConnectionState::Connected;
}

QColor IoStateModel::colorForRow(const Row &row)
{
    if (!row.available) return QColor(QStringLiteral("#666666"));
    return row.value ? QColor(QStringLiteral("#4CAF50"))
                     : QColor(QStringLiteral("#999999"));
}

bool IoStateModel::sameRows(const QVector<Row> &left, const QVector<Row> &right)
{
    if (left.size() != right.size()) return false;
    for (int index = 0; index < left.size(); ++index) {
        const Row &a = left.at(index);
        const Row &b = right.at(index);
        if (a.direction != b.direction || a.channel != b.channel
            || a.value != b.value || a.available != b.available) {
            return false;
        }
    }
    return true;
}

QVector<IoStateModel::Row> IoStateModel::rowsForSnapshot(
    const IoSnapshot &snapshot, ConnectionState state) const
{
    QVector<Row> rows;
    rows.reserve(16);
    const bool connected = isConnected(state);
    for (int index = 0; index < 8; ++index) {
        rows.append({QStringLiteral("DI"), index + 1,
                     connected && index < snapshot.digitalInputs.size()
                         ? snapshot.digitalInputs.at(index) : false,
                     connected && index < snapshot.digitalInputs.size()});
    }
    for (int index = 0; index < 8; ++index) {
        rows.append({QStringLiteral("DO"), index + 1,
                     connected && index < snapshot.digitalOutputs.size()
                         ? snapshot.digitalOutputs.at(index) : false,
                     connected && index < snapshot.digitalOutputs.size()});
    }
    return rows;
}

} // namespace newvisi
