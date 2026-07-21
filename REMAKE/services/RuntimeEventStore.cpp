#include "services/RuntimeEventStore.h"

namespace newvisi {

void RuntimeEventStore::appendAlarm(const AlarmEvent &alarm)
{
    QMutexLocker locker(&m_mutex);
    m_alarms.append(alarm);
}

QVector<AlarmEvent> RuntimeEventStore::alarms() const
{
    QMutexLocker locker(&m_mutex);
    return m_alarms;
}

void RuntimeEventStore::updateIo(const IoSnapshot &snapshot)
{
    QMutexLocker locker(&m_mutex);
    m_io = snapshot;
}

IoSnapshot RuntimeEventStore::io() const
{
    QMutexLocker locker(&m_mutex);
    return m_io;
}

void RuntimeEventStore::setConnectionState(ConnectionState state,
                                           const QString &detail)
{
    QMutexLocker locker(&m_mutex);
    m_connectionState = state;
    m_connectionDetail = detail.trimmed();
}

ConnectionState RuntimeEventStore::connectionState() const
{
    QMutexLocker locker(&m_mutex);
    return m_connectionState;
}

QString RuntimeEventStore::connectionDetail() const
{
    QMutexLocker locker(&m_mutex);
    return m_connectionDetail;
}

RuntimeEventSnapshot RuntimeEventStore::snapshot() const
{
    QMutexLocker locker(&m_mutex);
    return {m_alarms, m_io, m_connectionState, m_connectionDetail};
}

void RuntimeEventStore::clear()
{
    QMutexLocker locker(&m_mutex);
    m_alarms.clear();
    m_io = {};
    m_connectionState = ConnectionState::OfflineStub;
    m_connectionDetail.clear();
}

} // namespace newvisi
