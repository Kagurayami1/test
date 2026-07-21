#ifndef NEWVISI_HARDWARECALLGUARD_H
#define NEWVISI_HARDWARECALLGUARD_H

#include "models/OperationResult.h"

#include <functional>

namespace newvisi {

class HardwareCallGuard
{
public:
    static OperationResult invoke(const QString &operation,
                                  const std::function<OperationResult()> &function);
};

} // namespace newvisi

#endif // NEWVISI_HARDWARECALLGUARD_H
