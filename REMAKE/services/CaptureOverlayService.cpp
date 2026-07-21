#include "services/CaptureOverlayService.h"

namespace newvisi {

OperationResult CaptureOverlayService::run(const CaptureOverlayRequest &request,
                                            ICameraBackend &camera,
                                            IRobotBackend &robot,
                                            CaptureOverlayOutput &output,
                                            const CancellationToken &token) const
{
    if (request.capturePath.trimmed().isEmpty()
        || request.handEyePath.trimmed().isEmpty()
        || request.overlayConfigPath.trimmed().isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("采集、手眼和叠加配置路径不能为空"));
    }
    if (token.isCancellationRequested()) {
        return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("采集任务已取消"));
    }

    OperationResult result = robot.readTelemetry(output.telemetry, token);
    if (!result) return result;
    result = camera.capturePointCloud(request.capturePath, token);
    if (!result) return result;
    result = m_geometry.loadPcd(request.capturePath, output.cameraCloud, request.maxPoints, token);
    if (!result) return result;

    QMatrix4x4 handEye;
    result = m_transform.loadHandEyeMatrix(request.handEyePath, handEye);
    if (!result) return result;
    PointCloudOverlayConfig config;
    result = m_workpieceData.loadOverlayConfig(request.overlayConfigPath, config);
    if (!result) return result;
    return m_transform.transformCaptureToSimulation(output.cameraCloud,
                                                    output.telemetry.tcp,
                                                    handEye,
                                                    config,
                                                    output.simulationCloud,
                                                    token);
}

TaskHandle *CaptureOverlayService::submit(TaskExecutor &executor,
                                          const CaptureOverlayRequest &request,
                                          ICameraBackend &camera,
                                          IRobotBackend &robot,
                                          std::shared_ptr<CaptureOverlayOutput> output) const
{
    return executor.submit(QStringLiteral("capture-overlay"),
                           [this, request, &camera, &robot, output](const CancellationToken &token) {
        if (!output) {
            return OperationResult::failure(ErrorCode::InvalidArgument,
                                            QStringLiteral("采集输出容器不能为空"));
        }
        return run(request, camera, robot, *output, token);
    });
}

} // namespace newvisi
