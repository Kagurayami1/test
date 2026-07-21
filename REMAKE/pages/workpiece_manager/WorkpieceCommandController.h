#ifndef NEWVISI_WORKPIECECOMMANDCONTROLLER_H
#define NEWVISI_WORKPIECECOMMANDCONTROLLER_H

#include "services/WorkpieceOperationsService.h"

namespace newvisi {

// Source compatibility for existing manager-page callers and tests. The actual
// command implementation lives in the page-independent services layer.
using WorkpieceCommandController = WorkpieceOperationsService;

} // namespace newvisi

#endif // NEWVISI_WORKPIECECOMMANDCONTROLLER_H
