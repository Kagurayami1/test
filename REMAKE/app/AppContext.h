#ifndef NEWVISI_APPCONTEXT_H
#define NEWVISI_APPCONTEXT_H

#include "models/AppStatusModel.h"
#include "services/AppLogService.h"
#include "services/ResourceLocator.h"
#include "services/RuntimeEventStore.h"
#include "services/TaskExecutor.h"

#include <QObject>

namespace newvisi {

class AppContext : public QObject
{
    Q_OBJECT

public:
    explicit AppContext(QDir resourceRoot = {}, QDir runtimeRoot = {}, QObject *parent = nullptr);
    ~AppContext() override;

    ResourceLocator &resources() noexcept { return m_resources; }
    AppLogService &log() noexcept { return m_log; }
    AppStatusModel &status() noexcept { return m_status; }
    RuntimeEventStore &runtimeEvents() noexcept { return m_runtimeEvents; }
    TaskExecutor &tasks() noexcept { return m_tasks; }

    bool shutdown(int timeoutMs = 5000);

private:
    ResourceLocator m_resources;
    AppLogService m_log;
    AppStatusModel m_status;
    RuntimeEventStore m_runtimeEvents;
    TaskExecutor m_tasks;
    bool m_shutdown = false;
};

} // namespace newvisi

#endif // NEWVISI_APPCONTEXT_H
