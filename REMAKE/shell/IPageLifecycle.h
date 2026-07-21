#ifndef NEWVISI_IPAGELIFECYCLE_H
#define NEWVISI_IPAGELIFECYCLE_H

#include "models/OperationResult.h"

namespace newvisi {

class IPageLifecycle
{
public:
    virtual ~IPageLifecycle() = default;
    virtual OperationResult onPageActivated() = 0;
    virtual void onPageDeactivated() = 0;
};

} // namespace newvisi

#endif // NEWVISI_IPAGELIFECYCLE_H
