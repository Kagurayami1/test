#ifndef NEWVISI_HARDWAREPARAMETERVALIDATOR_H
#define NEWVISI_HARDWAREPARAMETERVALIDATOR_H

#include "models/HardwareTypes.h"
#include "models/OperationResult.h"

namespace newvisi {

class HardwareParameterValidator
{
public:
    static OperationResult validate(const QVector<DeviceParameterSpec> &specs,
                                    const QVariantMap &parameters,
                                    QVariantMap &normalized);
};

} // namespace newvisi

#endif // NEWVISI_HARDWAREPARAMETERVALIDATOR_H
