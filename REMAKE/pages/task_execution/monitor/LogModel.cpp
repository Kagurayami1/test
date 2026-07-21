#include "pages/task_execution/monitor/LogModel.h"

#include <QMetaObject>
#include <QMutexLocker>

namespace newvisi {
namespace {

QString levelName(LogLevel level)
{
    switch (level) {
    case LogLevel::Debug: return QStringLiteral("DEBUG");
    case LogLevel::Info: return QStringLiteral("INFO");
    case LogLevel::Warning: return QStringLiteral("WARN");
    case LogLevel::Error: return QStringLiteral("ERROR");
    }
    return QStringLiteral("INFO");
}

} // namespace

LogModel::LogModel(AppLogService &service, int capacity, QObject *parent)
    : QAbstractListModel(parent)
    , m_capacity(qMax(1, capacity))
{
    const QVector<AppLogEntry> existing = service.entries();
    const int first = qMax(0, existing.size() - m_capacity);
    m_rows.reserve(existing.size() - first);
    for (int index = first; index < existing.size(); ++index) {
        m_rows.append(fromEntry(existing.at(index)));
    }

    connect(&service, &AppLogService::entryAdded, this,
            [this](const QString &level,
                   const QString &category,
                   const QString &message,
                   const QDateTime &timestamp) {
                appendLog(level, category, message, timestamp);
            },
            Qt::DirectConnection);
}

int LogModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : m_rows.size();
}

QVariant LogModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_rows.size()) {
        return {};
    }
    const Row &row = m_rows.at(index.row());
    switch (role) {
    case Qt::DisplayRole:
    case LineRole: return lineForRow(row);
    case Qt::ForegroundRole:
    case ColorRole: return colorForLevel(row.level);
    case TimestampRole: return row.timestamp;
    case LevelRole: return row.level;
    case CategoryRole: return row.category;
    case MessageRole: return row.message;
    default: return {};
    }
}

QHash<int, QByteArray> LogModel::roleNames() const
{
    return {{TimestampRole, "timestamp"},
            {LevelRole, "level"},
            {CategoryRole, "category"},
            {MessageRole, "message"},
            {LineRole, "line"},
            {ColorRole, "color"}};
}

void LogModel::appendLog(const QString &level,
                         const QString &category,
                         const QString &message,
                         const QDateTime &timestamp)
{
    enqueue({timestamp.isValid() ? timestamp : QDateTime::currentDateTime(),
             normalizedLevel(level), category.trimmed(), message});
}

void LogModel::clear()
{
    {
        QMutexLocker locker(&m_pendingMutex);
        m_pendingRows.clear();
    }
    if (m_rows.isEmpty()) return;
    beginResetModel();
    m_rows.clear();
    endResetModel();
}

void LogModel::drainPending()
{
    QVector<Row> pending;
    {
        QMutexLocker locker(&m_pendingMutex);
        pending.swap(m_pendingRows);
        m_drainScheduled = false;
    }
    if (pending.isEmpty()) return;

    if (pending.size() >= m_capacity) {
        beginResetModel();
        m_rows = pending.sliced(pending.size() - m_capacity);
        endResetModel();
        return;
    }

    const int overflow = qMax(0, m_rows.size() + pending.size() - m_capacity);
    if (overflow > 0) {
        beginRemoveRows({}, 0, overflow - 1);
        m_rows.remove(0, overflow);
        endRemoveRows();
    }
    const int first = m_rows.size();
    const int last = first + pending.size() - 1;
    beginInsertRows({}, first, last);
    m_rows += pending;
    endInsertRows();
}

LogModel::Row LogModel::fromEntry(const AppLogEntry &entry)
{
    return {entry.timestamp, levelName(entry.level), entry.category, entry.message};
}

QString LogModel::normalizedLevel(const QString &level)
{
    const QString normalized = level.trimmed().toUpper();
    if (normalized == QStringLiteral("WARNING")) return QStringLiteral("WARN");
    if (normalized == QStringLiteral("ERROR")
        || normalized == QStringLiteral("WARN")
        || normalized == QStringLiteral("DEBUG")) {
        return normalized;
    }
    return QStringLiteral("INFO");
}

QColor LogModel::colorForLevel(const QString &level)
{
    if (level == QStringLiteral("ERROR")) return QColor(QStringLiteral("#ff6b78"));
    if (level == QStringLiteral("WARN")) return QColor(QStringLiteral("#ffc857"));
    return QColor(QStringLiteral("#9aa9b8"));
}

QString LogModel::lineForRow(const Row &row)
{
    return QStringLiteral("[%1] [%2] %3")
        .arg(row.timestamp.toString(QStringLiteral("HH:mm:ss")), row.level,
             row.message);
}

void LogModel::enqueue(Row row)
{
    bool scheduleDrain = false;
    {
        QMutexLocker locker(&m_pendingMutex);
        m_pendingRows.append(std::move(row));
        if (m_pendingRows.size() > m_capacity * 2) {
            m_pendingRows.remove(0, m_pendingRows.size() - m_capacity);
        }
        if (!m_drainScheduled) {
            m_drainScheduled = true;
            scheduleDrain = true;
        }
    }
    if (scheduleDrain) {
        QMetaObject::invokeMethod(this, &LogModel::drainPending,
                                  Qt::QueuedConnection);
    }
}

} // namespace newvisi
