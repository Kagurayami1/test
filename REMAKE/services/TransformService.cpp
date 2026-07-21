#include "services/TransformService.h"

#include <QFile>
#include <QRegularExpression>
#include <QtMath>
#include <cmath>

namespace newvisi {

QMatrix4x4 TransformService::homogeneousFromXyzRpy(const Pose6 &pose, bool anglesAreDegrees) const
{
    constexpr double pi = 3.14159265358979323846;
    const double factor = anglesAreDegrees ? pi / 180.0 : 1.0;
    const double rx = pose.rx * factor;
    const double ry = pose.ry * factor;
    const double rz = pose.rz * factor;
    const double cx = std::cos(rx), sx = std::sin(rx);
    const double cy = std::cos(ry), sy = std::sin(ry);
    const double cz = std::cos(rz), sz = std::sin(rz);
    QMatrix4x4 matrix;
    matrix.setToIdentity();
    matrix(0, 0) = float(cz * cy);
    matrix(0, 1) = float(cz * sy * sx - sz * cx);
    matrix(0, 2) = float(cz * sy * cx + sz * sx);
    matrix(1, 0) = float(sz * cy);
    matrix(1, 1) = float(sz * sy * sx + cz * cx);
    matrix(1, 2) = float(sz * sy * cx - cz * sx);
    matrix(2, 0) = float(-sy);
    matrix(2, 1) = float(cy * sx);
    matrix(2, 2) = float(cy * cx);
    matrix(0, 3) = float(pose.x);
    matrix(1, 3) = float(pose.y);
    matrix(2, 3) = float(pose.z);
    return matrix;
}

bool TransformService::isRigidTransform(const QMatrix4x4 &matrix, float tolerance) const
{
    if (qAbs(matrix(3, 0)) > tolerance || qAbs(matrix(3, 1)) > tolerance
        || qAbs(matrix(3, 2)) > tolerance || qAbs(matrix(3, 3) - 1.0F) > tolerance) {
        return false;
    }
    const QVector3D x(matrix(0, 0), matrix(1, 0), matrix(2, 0));
    const QVector3D y(matrix(0, 1), matrix(1, 1), matrix(2, 1));
    const QVector3D z(matrix(0, 2), matrix(1, 2), matrix(2, 2));
    const float determinant = QVector3D::dotProduct(x, QVector3D::crossProduct(y, z));
    return qAbs(x.lengthSquared() - 1.0F) <= tolerance
           && qAbs(y.lengthSquared() - 1.0F) <= tolerance
           && qAbs(z.lengthSquared() - 1.0F) <= tolerance
           && qAbs(QVector3D::dotProduct(x, y)) <= tolerance
           && qAbs(QVector3D::dotProduct(x, z)) <= tolerance
           && qAbs(QVector3D::dotProduct(y, z)) <= tolerance
           && qAbs(determinant - 1.0F) <= tolerance;
}

OperationResult TransformService::loadHandEyeMatrix(const QString &path, QMatrix4x4 &matrix) const
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("无法读取手眼矩阵：%1").arg(file.errorString()));
    }
    QString text = QString::fromUtf8(file.readAll());
    const int blockStart = text.indexOf(QStringLiteral("HANDEYE"), 0, Qt::CaseInsensitive);
    if (blockStart >= 0) {
        const int blockEnd = text.indexOf(QStringLiteral("END_HANDEYE"), blockStart, Qt::CaseInsensitive);
        text = text.mid(blockStart + QStringLiteral("HANDEYE").size(),
                        blockEnd < 0 ? -1 : blockEnd - blockStart - QStringLiteral("HANDEYE").size());
    }
    const QRegularExpression numberExpression(
        QStringLiteral("[-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][-+]?\\d+)?"));
    QRegularExpressionMatchIterator iterator = numberExpression.globalMatch(text);
    QVector<double> values;
    while (iterator.hasNext()) values.append(iterator.next().captured().toDouble());
    if (values.size() != 16) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("手眼矩阵必须包含 16 个数，实际 %1").arg(values.size()));
    }
    matrix.setToIdentity();
    for (int row = 0; row < 4; ++row) {
        for (int column = 0; column < 4; ++column) {
            matrix(row, column) = float(values[row * 4 + column]);
        }
    }
    if (!isRigidTransform(matrix, 5.0e-3F)) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("手眼矩阵不是有效刚体变换"));
    }
    return OperationResult::success();
}

OperationResult TransformService::transformCaptureToSimulation(
    const PointCloudData &cameraCloud,
    const Pose6 &robotTcpMillimetersDegrees,
    const QMatrix4x4 &handEyeEffectorFromCamera,
    const PointCloudOverlayConfig &config,
    PointCloudData &simulationCloud,
    const CancellationToken &token) const
{
    simulationCloud = {};
    simulationCloud.unit = QStringLiteral("m");
    if (cameraCloud.points.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("相机点云为空"));
    }
    if (!isRigidTransform(handEyeEffectorFromCamera, 5.0e-3F)) {
        return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("手眼矩阵无效"));
    }
    const QMatrix4x4 robotFromEffector = homogeneousFromXyzRpy(robotTcpMillimetersDegrees, true);
    const QMatrix4x4 robotFromCamera = robotFromEffector * handEyeEffectorFromCamera;
    const QVector3D cameraSigns(config.cameraFlipX ? -1.0F : 1.0F,
                                config.cameraFlipY ? -1.0F : 1.0F,
                                config.cameraFlipZ ? -1.0F : 1.0F);
    const QVector3D displaySigns(config.flipX ? -1.0F : 1.0F,
                                 config.flipY ? -1.0F : 1.0F,
                                 config.flipZ ? -1.0F : 1.0F);
    simulationCloud.points.reserve(cameraCloud.points.size());
    for (const QVector3D &cameraPoint : cameraCloud.points) {
        if (token.isCancellationRequested()) {
            return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("点云转换已取消"));
        }
        const QVector3D corrected(cameraPoint.x() * cameraSigns.x(),
                                  cameraPoint.y() * cameraSigns.y(),
                                  cameraPoint.z() * cameraSigns.z());
        QVector3D point = robotFromCamera.map(corrected) * 0.001F;
        if (config.simulationFromRobotBase) point = config.simulationFromRobotBase->map(point);
        point = QVector3D(point.x() * displaySigns.x(), point.y() * displaySigns.y(),
                          point.z() * displaySigns.z()) + config.offsetMeters;
        if (qIsFinite(point.x()) && qIsFinite(point.y()) && qIsFinite(point.z())) {
            simulationCloud.points.append(point);
        }
    }
    if (simulationCloud.points.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("转换后没有有限点"));
    }
    if (!qFuzzyIsNull(config.localYawDegrees)) {
        QVector3D center;
        for (const QVector3D &point : simulationCloud.points) center += point;
        center /= float(simulationCloud.points.size());
        const float radians = qDegreesToRadians(config.localYawDegrees);
        const float cosine = std::cos(radians), sine = std::sin(radians);
        for (QVector3D &point : simulationCloud.points) {
            const QVector3D local = point - center;
            point = center + QVector3D(cosine * local.x() - sine * local.y(),
                                       sine * local.x() + cosine * local.y(), local.z());
        }
    }
    if (config.usePcdColor && cameraCloud.hasColors()
        && cameraCloud.colors.size() == simulationCloud.points.size()) {
        simulationCloud.colors = cameraCloud.colors;
    } else {
        const QColor color = config.pointColor.value_or(QColor(38, 224, 255));
        simulationCloud.colors.fill(color, simulationCloud.points.size());
    }
    return OperationResult::success({}, {{QStringLiteral("pointCount"), simulationCloud.points.size()}});
}

} // namespace newvisi
