#ifndef NEWVISI_GEOMETRYSERVICE_H
#define NEWVISI_GEOMETRYSERVICE_H

#include "models/CancellationToken.h"
#include "models/GeometryData.h"
#include "models/OperationResult.h"

#include <QImage>
#include <QSize>

namespace newvisi {

class GeometryService
{
public:
    OperationResult loadPcd(const QString &path, PointCloudData &cloud, int maxPoints = 600000,
                            const CancellationToken &token = CancellationToken()) const;
    OperationResult loadStl(const QString &path, MeshData &mesh,
                            const CancellationToken &token = CancellationToken()) const;
    OperationResult alignStlMeshToReference(
        const QString &stlPath, MeshData &mesh, const QVector<WeldSeam> &welds = {},
        const CancellationToken &token = CancellationToken()) const;
    QImage createThumbnail(const MeshData &mesh, const QSize &size) const;
    double polylineLength(const QVector<QVector3D> &points) const;
};

} // namespace newvisi

#endif // NEWVISI_GEOMETRYSERVICE_H
