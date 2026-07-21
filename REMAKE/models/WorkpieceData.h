#ifndef NEWVISI_WORKPIECEDATA_H
#define NEWVISI_WORKPIECEDATA_H

#include <QDateTime>
#include <QImage>
#include <QMatrix4x4>
#include <QQuaternion>
#include <QString>
#include <QVector3D>
#include <array>
#include <optional>

namespace newvisi {

enum class WorkpieceKind { Stl, Pcd };

struct WorkpieceCatalogEntry
{
    QString filePath;
    QString name;
    QString category;
    QString subcategory;
    qint64 sizeBytes = 0;
    QDateTime modifiedAt;
    WorkpieceKind kind = WorkpieceKind::Stl;
    QString weldSidecarPath;
    int weldCount = 0;
    bool hasWeldSidecar = false;
};

// Page-neutral state pushed into the reusable workpiece details view.
// The view does not query a catalog, controller, or renderer itself.
struct WorkpieceDetailsState
{
    std::optional<WorkpieceCatalogEntry> entry;
    QImage thumbnail;
    QString thumbnailState;
    bool busy = false;
    bool previewAlreadyOpen = false;
};

QString workpieceKindLabel(WorkpieceKind kind);
QString workpieceSizeLabel(qint64 bytes);
QString workpieceCategoryLabel(const WorkpieceCatalogEntry &entry);
QString workpieceModifiedLabel(const WorkpieceCatalogEntry &entry);
QString workpieceMetaLabel(const WorkpieceCatalogEntry &entry);

struct RegistrationMetrics
{
    QString coarseMethod;
    QString fineMethod;
    double fitness = 0.0;
    double rmseMillimeters = 0.0;
    int sourcePointCount = 0;
    int sampledStlPointCount = 0;
    int durationMilliseconds = 0;
};

struct WorkpiecePoseResult
{
    int schemaVersion = 1;
    QString workpieceId;
    QString workpieceName;
    QString stlPath;
    QString frame;
    QMatrix4x4 transform;
    QVector3D positionMillimeters;
    QQuaternion quaternionWxyz;
    RegistrationMetrics registration;
    std::optional<std::array<double, 6>> captureTcpMillimetersDegrees;
    bool collisionEnabled = true;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEDATA_H
