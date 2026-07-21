#include "services/AppLogService.h"

#include <QFile>
#include <QDir>
#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonObject>

namespace newvisi {

AppLogService::AppLogService(QString logFilePath, QObject *parent)
    : QObject(parent)
    , m_logFilePath(std::move(logFilePath))
{
}

QString AppLogService::levelName(LogLevel level)
{
    switch (level) {
    case LogLevel::Debug: return QStringLiteral("DEBUG");
    case LogLevel::Info: return QStringLiteral("INFO");
    case LogLevel::Warning: return QStringLiteral("WARN");
    case LogLevel::Error: return QStringLiteral("ERROR");
    }
    return QStringLiteral("INFO");
}

void AppLogService::append(LogLevel level, const QString &message, const QString &category)
{
    const AppLogEntry entry{QDateTime::currentDateTime(), level, category, message};
    {
        QMutexLocker locker(&m_mutex);
        m_entries.append(entry);
    }
    if (!m_logFilePath.isEmpty()) {
        flushEntry(entry);
    }
    emit entryAdded(levelName(level), category, message, entry.timestamp);
}

QVector<AppLogEntry> AppLogService::entries() const
{
    QMutexLocker locker(&m_mutex);
    return m_entries;
}

OperationResult AppLogService::flushEntry(const AppLogEntry &entry)
{
    QMutexLocker fileLocker(&m_fileMutex);
    const QFileInfo info(m_logFilePath);
    if (!QDir().mkpath(info.absolutePath())) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("无法创建日志目录：%1").arg(info.absolutePath()));
    }
    QFile file(m_logFilePath);
    if (!file.open(QIODevice::WriteOnly | QIODevice::Append | QIODevice::Text)) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("无法写入日志：%1").arg(file.errorString()));
    }
    const QJsonObject row{
        {QStringLiteral("timestamp"), entry.timestamp.toString(Qt::ISODateWithMs)},
        {QStringLiteral("level"), levelName(entry.level)},
        {QStringLiteral("category"), entry.category},
        {QStringLiteral("message"), entry.message},
    };
    file.write(QJsonDocument(row).toJson(QJsonDocument::Compact));
    file.write("\n");
    return OperationResult::success();
}

} // namespace newvisi
