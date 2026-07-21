#ifndef NEWVISI_TELEMETRYSERVICE_H
#define NEWVISI_TELEMETRYSERVICE_H

#include "hardware/IRobotBackend.h"
#include "services/TaskExecutor.h"

#include <memory>

namespace newvisi {

class TelemetryService
{
public:
    TaskHandle *requestRobotSnapshot(TaskExecutor &executor,
                                     IRobotBackend &backend,
                                     std::shared_ptr<TelemetrySnapshot> output,
                                     int timeoutMs = 1000) const;
    TaskHandle *requestIoSnapshot(TaskExecutor &executor,
                                  IRobotBackend &backend,
                                  std::shared_ptr<IoSnapshot> output,
                                  int timeoutMs = 1000) const;
};

} // namespace newvisi

#endif // NEWVISI_TELEMETRYSERVICE_H
