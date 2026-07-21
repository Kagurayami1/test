#ifndef NEWVISI_RUNTIMEEVENTSTORE_H
#define NEWVISI_RUNTIMEEVENTSTORE_H

#include "models/HardwareTypes.h"

#include <QMutex>
#include <QString>

namespace newvisi {

struct RuntimeEventSnapshot
{
    QVector<AlarmEvent> alarms;
    IoSnapshot io;
    ConnectionState connectionState = ConnectionState::OfflineStub;
    QString connectionDetail;
};

class RuntimeEventStore
{
public:
    void appendAlarm(const AlarmEvent &alarm);
    QVector<AlarmEvent> alarms() const;
    void updateIo(const IoSnapshot &snapshot);
    IoSnapshot io() const;
    void setConnectionState(ConnectionState state, const QString &detail = {});
    ConnectionState connectionState() const;
    QString connectionDetail() const;
    RuntimeEventSnapshot snapshot() const;
    void clear();

private:
    mutable QMutex m_mutex;
    QVector<AlarmEvent> m_alarms;
    IoSnapshot m_io;
    ConnectionState m_connectionState = ConnectionState::OfflineStub;
    QString m_connectionDetail;
};

} // namespace newvisi

#endif // NEWVISI_RUNTIMEEVENTSTORE_H
