#ifndef NEWVISI_CONTINUOUSSURFACESELECTOR_H
#define NEWVISI_CONTINUOUSSURFACESELECTOR_H

#include "models/GeometryData.h"

#include <QVector>

namespace newvisi {

class ContinuousSurfaceSelector
{
public:
    static constexpr double defaultMaximumAngleDegrees() noexcept { return 35.0; }

    static QVector<int> select(
        const MeshData &mesh,
        int seedTriangle,
        double maximumAngleDegrees = defaultMaximumAngleDegrees());
};

} // namespace newvisi

#endif // NEWVISI_CONTINUOUSSURFACESELECTOR_H
