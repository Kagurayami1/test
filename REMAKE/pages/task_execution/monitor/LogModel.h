#ifndef NEWVISI_LOGMODEL_H
#define NEWVISI_LOGMODEL_H

#include "services/AppLogService.h"

#include <QAbstractListModel>
#include <QColor>
#include <QMutex>
#include <QVector>

namespace newvisi {

class LogModel final : public QAbstractListModel
{
    Q_OBJECT

public:
    enum Role {
        TimestampRole = Qt::UserRole + 1,
        LevelRole,
        CategoryRole,
        MessageRole,
        LineRole,
        ColorRole,
    };

    explicit LogModel(AppLogService &service,
                      int capacity = 500,
                      QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index,
                  int role = Qt::DisplayRole) const override;
    QHash<int, QByteArray> roleNames() const override;

    int capacity() const noexcept { return m_capacity; }
    void appendLog(const QString &level,
                   const QString &category,
                   const QString &message,
                   const QDateTime &timestamp = QDateTime::currentDateTime());
    void clear();

private slots:
    void drainPending();

private:
    struct Row
    {
        QDateTime timestamp;
        QString level;
        QString category;
        QString message;
    };

    static Row fromEntry(const AppLogEntry &entry);
    static QString normalizedLevel(const QString &level);
    static QColor colorForLevel(const QString &level);
    static QString lineForRow(const Row &row);
    void enqueue(Row row);

    int m_capacity;
    QVector<Row> m_rows;
    QMutex m_pendingMutex;
    QVector<Row> m_pendingRows;
    bool m_drainScheduled = false;
};

} // namespace newvisi

#endif // NEWVISI_LOGMODEL_H
