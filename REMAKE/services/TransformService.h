#ifndef NEWVISI_TRANSFORMSERVICE_H
#define NEWVISI_TRANSFORMSERVICE_H

#include "models/CancellationToken.h"
#include "models/GeometryData.h"
#include "models/HardwareTypes.h"
#include "models/OperationResult.h"

namespace newvisi {

class TransformService
{
public:
    QMatrix4x4 homogeneousFromXyzRpy(const Pose6 &pose, bool anglesAreDegrees = true) const;
    bool isRigidTransform(const QMatrix4x4 &matrix, float tolerance = 1.0e-4F) const;
    OperationResult loadHandEyeMatrix(const QString &path, QMatrix4x4 &matrix) const;
    OperationResult transformCaptureToSimulation(const PointCloudData &cameraCloud,
                                                 const Pose6 &robotTcpMillimetersDegrees,
                                                 const QMatrix4x4 &handEyeEffectorFromCamera,
                                                 const PointCloudOverlayConfig &config,
                                                 PointCloudData &simulationCloud,
                                                 const CancellationToken &token = CancellationToken()) const;
};

} // namespace newvisi

#endif // NEWVISI_TRANSFORMSERVICE_H
