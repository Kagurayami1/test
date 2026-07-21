#ifndef NEWVISI_WORKPIECEDATASERVICE_H
#define NEWVISI_WORKPIECEDATASERVICE_H

#include "models/CancellationToken.h"
#include "models/GeometryData.h"
#include "models/OperationResult.h"
#include "models/WorkpieceData.h"

#include <QDir>

namespace newvisi {

class WorkpieceDataService
{
public:
    QVector<WorkpieceCatalogEntry> scanCatalog(const QDir &root) const;
    OperationResult scanCatalog(const QDir &root,
                                QVector<WorkpieceCatalogEntry> &entries,
                                const CancellationToken &token) const;
    std::optional<WorkpieceCatalogEntry> inspectCatalogEntry(
        const QDir &root, const QString &workpiecePath) const;
    QString weldSidecarPath(const QString &workpiecePath) const;

    OperationResult validateWorkpieceName(const QString &name) const;
    OperationResult importWorkpiece(const QString &sourcePath,
                                    const QDir &catalogRoot,
                                    const QString &category,
                                    const QString &subcategory,
                                    QString &importedPath,
                                    const CancellationToken &token = CancellationToken()) const;
    OperationResult renameWorkpiece(const QString &workpiecePath,
                                    const QString &newName,
                                    QString &renamedPath) const;
    OperationResult deleteWorkpiece(const QString &workpiecePath) const;

    OperationResult loadWeldSidecar(const QString &path, QVector<WeldSeam> &seams) const;
    OperationResult loadPoseResult(const QString &path, WorkpiecePoseResult &pose) const;
    OperationResult loadOverlayConfig(const QString &path, PointCloudOverlayConfig &config) const;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEDATASERVICE_H
