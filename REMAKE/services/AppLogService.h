#ifndef NEWVISI_APPLOGSERVICE_H
#define NEWVISI_APPLOGSERVICE_H

#include "models/OperationResult.h"

#include <QDateTime>
#include <QMutex>
#include <QObject>
#include <QVector>

namespace newvisi {

enum class LogLevel { Debug, Info, Warning, Error };

struct AppLogEntry
{
    QDateTime timestamp;
    LogLevel level = LogLevel::Info;
    QString category;
    QString message;
};

class AppLogService : public QObject
{
    Q_OBJECT

public:
    explicit AppLogService(QString logFilePath = {}, QObject *parent = nullptr);

    void append(LogLevel level, const QString &message, const QString &category = {});
    QVector<AppLogEntry> entries() const;
    QString logFilePath() const { return m_logFilePath; }
    OperationResult flushEntry(const AppLogEntry &entry);

signals:
    void entryAdded(QString level, QString category, QString message, QDateTime timestamp);

private:
    static QString levelName(LogLevel level);

    QString m_logFilePath;
    mutable QMutex m_mutex;
    mutable QMutex m_fileMutex;
    QVector<AppLogEntry> m_entries;
};

} // namespace newvisi

#endif // NEWVISI_APPLOGSERVICE_H
