#ifndef NEWVISI_CAPTUREOVERLAYSERVICE_H
#define NEWVISI_CAPTUREOVERLAYSERVICE_H

#include "hardware/ICameraBackend.h"
#include "hardware/IRobotBackend.h"
#include "models/GeometryData.h"
#include "services/GeometryService.h"
#include "services/TaskExecutor.h"
#include "services/TransformService.h"
#include "services/WorkpieceDataService.h"

#include <memory>

namespace newvisi {

struct CaptureOverlayRequest
{
    QString capturePath;
    QString handEyePath;
    QString overlayConfigPath;
    int maxPoints = 600000;
};

struct CaptureOverlayOutput
{
    TelemetrySnapshot telemetry;
    PointCloudData cameraCloud;
    PointCloudData simulationCloud;
};

class CaptureOverlayService
{
public:
    OperationResult run(const CaptureOverlayRequest &request,
                        ICameraBackend &camera,
                        IRobotBackend &robot,
                        CaptureOverlayOutput &output,
                        const CancellationToken &token = {}) const;

    TaskHandle *submit(TaskExecutor &executor,
                       const CaptureOverlayRequest &request,
                       ICameraBackend &camera,
                       IRobotBackend &robot,
                       std::shared_ptr<CaptureOverlayOutput> output) const;

private:
    GeometryService m_geometry;
    TransformService m_transform;
    WorkpieceDataService m_workpieceData;
};

} // namespace newvisi

#endif // NEWVISI_CAPTUREOVERLAYSERVICE_H
