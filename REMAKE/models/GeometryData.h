#ifndef NEWVISI_GEOMETRYDATA_H
#define NEWVISI_GEOMETRYDATA_H

#include <QColor>
#include <QMatrix4x4>
#include <QString>
#include <QVector>
#include <QVector3D>
#include <optional>

namespace newvisi {

struct PointCloudData
{
    QVector<QVector3D> points;
    QVector<QColor> colors;
    QString unit = QStringLiteral("mm");

    bool hasColors() const noexcept { return colors.size() == points.size(); }
};

struct Triangle
{
    QVector3D normal;
    QVector3D a;
    QVector3D b;
    QVector3D c;
};

struct MeshData
{
    QVector<Triangle> triangles;
    QVector3D boundsMin;
    QVector3D boundsMax;
    QString unit = QStringLiteral("mm");
};

struct WeldSeam
{
    QString id;
    QString label;
    QVector<QVector3D> points;
    QString unit = QStringLiteral("mm");
    std::optional<QVector3D> faceNormalA;
    std::optional<QVector3D> faceNormalB;
    std::optional<QVector3D> bisectorNormal45Deg;
};

struct PointCloudOverlayConfig
{
    bool cameraFlipX = false;
    bool cameraFlipY = false;
    bool cameraFlipZ = false;
    bool flipX = false;
    bool flipY = false;
    bool flipZ = false;
    QVector3D offsetMeters;
    std::optional<QMatrix4x4> simulationFromRobotBase;
    float localYawDegrees = 0.0F;
    bool usePcdColor = true;
    std::optional<QColor> pointColor;
};

} // namespace newvisi

#endif // NEWVISI_GEOMETRYDATA_H
