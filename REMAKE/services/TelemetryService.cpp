#include "services/TelemetryService.h"

#include <QElapsedTimer>

namespace newvisi {
namespace {

OperationResult applyTimeout(const OperationResult &result, qint64 elapsed, int timeoutMs)
{
    if (timeoutMs > 0 && elapsed > timeoutMs) {
        return OperationResult::failure(ErrorCode::Timeout,
                                        QStringLiteral("设备轮询超时"),
                                        {{QStringLiteral("elapsedMs"), elapsed},
                                         {QStringLiteral("timeoutMs"), timeoutMs}});
    }
    return result;
}

} // namespace

TaskHandle *TelemetryService::requestRobotSnapshot(TaskExecutor &executor,
                                                    IRobotBackend &backend,
                                                    std::shared_ptr<TelemetrySnapshot> output,
                                                    int timeoutMs) const
{
    return executor.submit(QStringLiteral("robot-telemetry"),
                           [&backend, output, timeoutMs](const CancellationToken &token) {
        if (!output) return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("遥测输出容器为空"));
        QElapsedTimer timer;
        timer.start();
        const OperationResult result = backend.readTelemetry(*output, token);
        return applyTimeout(result, timer.elapsed(), timeoutMs);
    });
}

TaskHandle *TelemetryService::requestIoSnapshot(TaskExecutor &executor,
                                                 IRobotBackend &backend,
                                                 std::shared_ptr<IoSnapshot> output,
                                                 int timeoutMs) const
{
    return executor.submit(QStringLiteral("robot-io"),
                           [&backend, output, timeoutMs](const CancellationToken &token) {
        if (!output) return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("IO 输出容器为空"));
        QElapsedTimer timer;
        timer.start();
        const OperationResult result = backend.readIo(*output, token);
        return applyTimeout(result, timer.elapsed(), timeoutMs);
    });
}

} // namespace newvisi
