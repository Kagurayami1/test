#include "pages/task_execution/monitor/AlarmModel.h"

#include <QColor>

namespace newvisi {

AlarmModel::AlarmModel(QObject *parent)
    : QAbstractListModel(parent)
{
}

int AlarmModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : m_alarms.size();
}

QVariant AlarmModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_alarms.size()) {
        return {};
    }
    const AlarmEvent &alarm = m_alarms.at(index.row());
    switch (role) {
    case Qt::DisplayRole:
    case LineRole: return lineForAlarm(alarm);
    case Qt::ForegroundRole:
    case ColorRole: return colorForAlarm(alarm);
    case TimestampRole: return alarm.timestamp;
    case CodeRole: return alarm.code;
    case MessageRole: return alarm.message;
    case SeverityRole: return normalizedSeverity(alarm.severity);
    case ActiveRole: return alarm.active;
    default: return {};
    }
}

QHash<int, QByteArray> AlarmModel::roleNames() const
{
    return {{TimestampRole, "timestamp"},
            {CodeRole, "code"},
            {MessageRole, "message"},
            {SeverityRole, "severity"},
            {ActiveRole, "active"},
            {LineRole, "line"},
            {ColorRole, "color"}};
}

void AlarmModel::replaceAlarms(const QVector<AlarmEvent> &alarms)
{
    const int first = qMax(0, alarms.size() - m_capacity);
    const QVector<AlarmEvent> next = alarms.sliced(first);
    if (next.size() == m_alarms.size()) {
        bool identical = true;
        for (int index = 0; index < next.size(); ++index) {
            if (!sameAlarm(next.at(index), m_alarms.at(index))) {
                identical = false;
                break;
            }
        }
        if (identical) return;
    }
    beginResetModel();
    m_alarms = next;
    endResetModel();
}

void AlarmModel::clear()
{
    if (m_alarms.isEmpty()) return;
    beginResetModel();
    m_alarms.clear();
    endResetModel();
}

bool AlarmModel::sameAlarm(const AlarmEvent &left, const AlarmEvent &right)
{
    return left.timestamp == right.timestamp
        && left.code == right.code
        && left.message == right.message
        && left.severity == right.severity
        && left.active == right.active;
}

QString AlarmModel::normalizedSeverity(const QString &severity)
{
    const QString normalized = severity.trimmed().toUpper();
    if (normalized == QStringLiteral("WARNING")) return QStringLiteral("WARN");
    if (normalized == QStringLiteral("ERROR")
        || normalized == QStringLiteral("WARN")) {
        return normalized;
    }
    return QStringLiteral("INFO");
}

QColor AlarmModel::colorForAlarm(const AlarmEvent &alarm)
{
    if (!alarm.active) return QColor(QStringLiteral("#666666"));
    const QString severity = normalizedSeverity(alarm.severity);
    if (severity == QStringLiteral("ERROR")) return QColor(QStringLiteral("#ff6b78"));
    if (severity == QStringLiteral("WARN")) return QColor(QStringLiteral("#ffc857"));
    return QColor(QStringLiteral("#d4d4d4"));
}

QString AlarmModel::lineForAlarm(const AlarmEvent &alarm)
{
    const QString timestamp = alarm.timestamp.isValid()
        ? alarm.timestamp.toString(QStringLiteral("HH:mm:ss"))
        : QStringLiteral("--:--:--");
    const QString state = alarm.active ? QString() : QStringLiteral(" [已恢复]");
    return QStringLiteral("[%1] [%2] %3%4")
        .arg(timestamp, normalizedSeverity(alarm.severity), alarm.message, state);
}

} // namespace newvisi
