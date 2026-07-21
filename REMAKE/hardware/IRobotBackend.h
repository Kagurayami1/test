#ifndef NEWVISI_IROBOTBACKEND_H
#define NEWVISI_IROBOTBACKEND_H

#include "models/CancellationToken.h"
#include "models/HardwareTypes.h"
#include "models/OperationResult.h"

namespace newvisi {

class IRobotBackend
{
public:
    virtual ~IRobotBackend() = default;

    virtual QString key() const = 0;
    virtual QString label() const = 0;
    virtual QVector<DeviceParameterSpec> parameterSpecs() const = 0;
    virtual OperationResult configure(const QVariantMap &parameters) = 0;
    virtual OperationResult connectDevice(const CancellationToken &token = {}) = 0;
    virtual OperationResult disconnectDevice() = 0;
    virtual HardwareStatus status() const = 0;
    virtual OperationResult readTelemetry(TelemetrySnapshot &snapshot,
                                          const CancellationToken &token = {}) = 0;
    virtual OperationResult readIo(IoSnapshot &snapshot,
                                   const CancellationToken &token = {}) = 0;
};

} // namespace newvisi

#endif // NEWVISI_IROBOTBACKEND_H
