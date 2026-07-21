#ifndef NEWVISI_ALARMMODEL_H
#define NEWVISI_ALARMMODEL_H

#include "models/HardwareTypes.h"

#include <QAbstractListModel>
#include <QColor>

namespace newvisi {

class AlarmModel final : public QAbstractListModel
{
    Q_OBJECT

public:
    enum Role {
        TimestampRole = Qt::UserRole + 1,
        CodeRole,
        MessageRole,
        SeverityRole,
        ActiveRole,
        LineRole,
        ColorRole,
    };

    explicit AlarmModel(QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index,
                  int role = Qt::DisplayRole) const override;
    QHash<int, QByteArray> roleNames() const override;

    void replaceAlarms(const QVector<AlarmEvent> &alarms);
    void clear();

private:
    static bool sameAlarm(const AlarmEvent &left, const AlarmEvent &right);
    static QString normalizedSeverity(const QString &severity);
    static QColor colorForAlarm(const AlarmEvent &alarm);
    static QString lineForAlarm(const AlarmEvent &alarm);

    QVector<AlarmEvent> m_alarms;
    int m_capacity = 200;
};

} // namespace newvisi

#endif // NEWVISI_ALARMMODEL_H
