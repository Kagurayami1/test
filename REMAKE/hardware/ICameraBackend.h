#ifndef NEWVISI_ICAMERABACKEND_H
#define NEWVISI_ICAMERABACKEND_H

#include "models/CancellationToken.h"
#include "models/HardwareTypes.h"
#include "models/OperationResult.h"

namespace newvisi {

class ICameraBackend
{
public:
    virtual ~ICameraBackend() = default;

    virtual QString key() const = 0;
    virtual QString label() const = 0;
    virtual QVector<DeviceParameterSpec> parameterSpecs() const = 0;
    virtual OperationResult configure(const QVariantMap &parameters) = 0;
    virtual OperationResult connectDevice(const CancellationToken &token = {}) = 0;
    virtual OperationResult disconnectDevice() = 0;
    virtual HardwareStatus status() const = 0;
    virtual OperationResult capturePointCloud(const QString &outputPath,
                                              const CancellationToken &token = {}) = 0;
};

} // namespace newvisi

#endif // NEWVISI_ICAMERABACKEND_H
