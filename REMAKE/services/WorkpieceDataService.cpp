#include "services/WorkpieceDataService.h"

#include <QDirIterator>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>
#include <QSaveFile>
#include <QSet>
#include <QtMath>
#include <algorithm>

namespace newvisi {
namespace {

OperationResult readJsonObject(const QString &path, QJsonObject &object)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("无法读取 JSON：%1").arg(file.errorString()),
                                        {{QStringLiteral("path"), path}});
    }
    QJsonParseError error;
    const QJsonDocument document = QJsonDocument::fromJson(file.readAll(), &error);
    if (error.error != QJsonParseError::NoError || !document.isObject()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("JSON 格式错误：%1").arg(error.errorString()),
                                        {{QStringLiteral("path"), path},
                                         {QStringLiteral("offset"), error.offset}});
    }
    object = document.object();
    return OperationResult::success();
}

bool finiteNumber(const QJsonValue &value)
{
    return value.isDouble() && qIsFinite(value.toDouble());
}

bool parseVector3(const QJsonValue &value, QVector3D &result)
{
    if (!value.isArray()) return false;
    const QJsonArray array = value.toArray();
    if (array.size() != 3 || !finiteNumber(array[0]) || !finiteNumber(array[1]) || !finiteNumber(array[2])) {
        return false;
    }
    result = QVector3D(float(array[0].toDouble()), float(array[1].toDouble()), float(array[2].toDouble()));
    return true;
}

std::optional<QVector3D> optionalVector3(const QJsonObject &object, const QString &key)
{
    if (!object.contains(key)) return std::nullopt;
    QVector3D value;
    return parseVector3(object.value(key), value) && !qFuzzyIsNull(value.lengthSquared())
               ? std::optional<QVector3D>(value)
               : std::nullopt;
}

OperationResult parseMatrix4(const QJsonValue &value, QMatrix4x4 &matrix, const QString &field)
{
    if (!value.isArray() || value.toArray().size() != 4) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("%1 必须是 4x4 数组").arg(field));
    }
    matrix.setToIdentity();
    const QJsonArray rows = value.toArray();
    for (int row = 0; row < 4; ++row) {
        if (!rows[row].isArray() || rows[row].toArray().size() != 4) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("%1 第 %2 行必须有 4 个数").arg(field).arg(row));
        }
        const QJsonArray columns = rows[row].toArray();
        for (int column = 0; column < 4; ++column) {
            if (!finiteNumber(columns[column])) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("%1[%2][%3] 必须是有限数值")
                                                    .arg(field).arg(row).arg(column));
            }
            matrix(row, column) = float(columns[column].toDouble());
        }
    }
    if (!qFuzzyCompare(matrix(3, 3), 1.0F)
        || !qFuzzyIsNull(matrix(3, 0)) || !qFuzzyIsNull(matrix(3, 1)) || !qFuzzyIsNull(matrix(3, 2))) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("%1 最后一行必须是 [0,0,0,1]").arg(field));
    }
    const QVector3D x(matrix(0, 0), matrix(1, 0), matrix(2, 0));
    const QVector3D y(matrix(0, 1), matrix(1, 1), matrix(2, 1));
    const QVector3D z(matrix(0, 2), matrix(1, 2), matrix(2, 2));
    const float determinant = QVector3D::dotProduct(x, QVector3D::crossProduct(y, z));
    if (qAbs(x.lengthSquared() - 1.0F) > 1.0e-3F
        || qAbs(y.lengthSquared() - 1.0F) > 1.0e-3F
        || qAbs(z.lengthSquared() - 1.0F) > 1.0e-3F
        || qAbs(determinant - 1.0F) > 1.0e-3F) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("%1 不是有效刚体变换").arg(field));
    }
    return OperationResult::success();
}

OperationResult requiredString(const QJsonObject &object, const QString &key, QString &value)
{
    if (!object.value(key).isString() || object.value(key).toString().trimmed().isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("缺少字符串字段：%1").arg(key),
                                        {{QStringLiteral("field"), key}});
    }
    value = object.value(key).toString().trimmed();
    return OperationResult::success();
}

OperationResult copyFileAtomically(const QString &sourcePath,
                                   const QString &destinationPath,
                                   const CancellationToken &token)
{
    QFile source(sourcePath);
    if (!source.open(QIODevice::ReadOnly)) {
        return OperationResult::failure(
            ErrorCode::IoError,
            QStringLiteral("无法读取导入文件：%1").arg(source.errorString()),
            {{QStringLiteral("path"), sourcePath}});
    }
    QSaveFile destination(destinationPath);
    if (!destination.open(QIODevice::WriteOnly)) {
        return OperationResult::failure(
            ErrorCode::IoError,
            QStringLiteral("无法写入工件目录：%1").arg(destination.errorString()),
            {{QStringLiteral("path"), destinationPath}});
    }

    constexpr qint64 chunkSize = 1024 * 1024;
    while (!source.atEnd()) {
        if (token.isCancellationRequested()) {
            destination.cancelWriting();
            return OperationResult::failure(ErrorCode::Cancelled,
                                            QStringLiteral("工件导入已取消"));
        }
        const QByteArray chunk = source.read(chunkSize);
        if (chunk.isEmpty() && source.error() != QFileDevice::NoError) {
            destination.cancelWriting();
            return OperationResult::failure(
                ErrorCode::IoError,
                QStringLiteral("读取导入文件失败：%1").arg(source.errorString()),
                {{QStringLiteral("path"), sourcePath}});
        }
        if (destination.write(chunk) != chunk.size()) {
            destination.cancelWriting();
            return OperationResult::failure(
                ErrorCode::IoError,
                QStringLiteral("写入工件文件失败：%1").arg(destination.errorString()),
                {{QStringLiteral("path"), destinationPath}});
        }
    }
    if (token.isCancellationRequested()) {
        destination.cancelWriting();
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("工件导入已取消"));
    }
    if (!destination.commit()) {
        return OperationResult::failure(
            ErrorCode::IoError,
            QStringLiteral("提交工件文件失败：%1").arg(destination.errorString()),
            {{QStringLiteral("path"), destinationPath}});
    }
    QFile imported(destinationPath);
    if (imported.open(QIODevice::ReadWrite)) {
        imported.setFileTime(QFileInfo(sourcePath).lastModified(),
                             QFileDevice::FileModificationTime);
    }
    return OperationResult::success();
}

bool hasWritePermission(const QFileInfo &info)
{
    const QFileDevice::Permissions permissions = info.permissions();
    return permissions.testFlag(QFileDevice::WriteOwner)
           || permissions.testFlag(QFileDevice::WriteUser)
           || permissions.testFlag(QFileDevice::WriteGroup)
           || permissions.testFlag(QFileDevice::WriteOther);
}

OperationResult validateCatalogSubpath(const QString &category, const QString &subcategory)
{
    QStringList parts;
    if (!category.trimmed().isEmpty()) parts.append(category.trimmed());
    if (!subcategory.trimmed().isEmpty()) parts.append(subcategory.trimmed());
    const QString relative = parts.join('/');
    if (relative.isEmpty()) return OperationResult::success();
    const QString clean = QDir::cleanPath(relative);
    if (QDir::isAbsolutePath(relative) || clean == QStringLiteral("..")
        || clean.startsWith(QStringLiteral("../"))
        || clean.startsWith(QStringLiteral("..\\"))) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("工件分类路径无效"));
    }
    return OperationResult::success();
}

} // namespace

QVector<WorkpieceCatalogEntry> WorkpieceDataService::scanCatalog(const QDir &root) const
{
    QVector<WorkpieceCatalogEntry> entries;
    scanCatalog(root, entries, CancellationToken());
    return entries;
}

OperationResult WorkpieceDataService::scanCatalog(const QDir &root,
                                                  QVector<WorkpieceCatalogEntry> &entries,
                                                  const CancellationToken &token) const
{
    entries.clear();
    if (token.isCancellationRequested()) {
        return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("工件目录扫描已取消"));
    }
    if (!root.exists()) {
        return OperationResult::success(QStringLiteral("工件目录为空"),
                                        {{QStringLiteral("count"), 0},
                                         {QStringLiteral("root"), root.absolutePath()}});
    }
    QDirIterator iterator(root.absolutePath(), QDir::Files, QDirIterator::Subdirectories);
    while (iterator.hasNext()) {
        if (token.isCancellationRequested()) {
            entries.clear();
            return OperationResult::failure(ErrorCode::Cancelled,
                                            QStringLiteral("工件目录扫描已取消"));
        }
        const QFileInfo info(iterator.next());
        const QString suffix = info.suffix().toLower();
        if (suffix != QStringLiteral("stl") && suffix != QStringLiteral("pcd")) continue;
        const QString relativeDirectory = root.relativeFilePath(info.absolutePath());
        const QStringList parts = QDir::cleanPath(relativeDirectory).split('/', Qt::SkipEmptyParts);
        WorkpieceCatalogEntry entry;
        entry.filePath = info.absoluteFilePath();
        entry.name = info.completeBaseName();
        entry.category = parts.isEmpty() || relativeDirectory == QStringLiteral(".")
                             ? QStringLiteral("未分类") : parts.first();
        entry.subcategory = parts.size() > 1 ? parts.mid(1).join('/') : QString();
        entry.sizeBytes = info.size();
        entry.modifiedAt = info.lastModified();
        entry.kind = suffix == QStringLiteral("pcd") ? WorkpieceKind::Pcd : WorkpieceKind::Stl;
        entry.weldSidecarPath = weldSidecarPath(entry.filePath);
        entry.hasWeldSidecar = QFileInfo::exists(entry.weldSidecarPath);
        if (entry.hasWeldSidecar) {
            QVector<WeldSeam> seams;
            if (loadWeldSidecar(entry.weldSidecarPath, seams)) {
                entry.weldCount = seams.size();
            }
        }
        entries.append(entry);
    }
    std::sort(entries.begin(), entries.end(), [](const auto &left, const auto &right) {
        return left.modifiedAt > right.modifiedAt;
    });
    return OperationResult::success({},
                                    {{QStringLiteral("count"), entries.size()},
                                     {QStringLiteral("root"), root.absolutePath()}});
}

std::optional<WorkpieceCatalogEntry> WorkpieceDataService::inspectCatalogEntry(
    const QDir &root, const QString &workpiecePath) const
{
    const QFileInfo info(workpiecePath);
    const QString suffix = info.suffix().toLower();
    if (!info.isFile() || (suffix != QStringLiteral("stl")
                           && suffix != QStringLiteral("pcd"))) {
        return std::nullopt;
    }

    const QString relativeDirectory = root.relativeFilePath(info.absolutePath());
    const QString cleanRelative = QDir::cleanPath(relativeDirectory);
    const bool insideCatalog = cleanRelative != QStringLiteral("..")
        && !cleanRelative.startsWith(QStringLiteral("../"))
        && !cleanRelative.startsWith(QStringLiteral("..\\"));
    const QStringList parts = insideCatalog
        ? cleanRelative.split('/', Qt::SkipEmptyParts) : QStringList();

    WorkpieceCatalogEntry entry;
    entry.filePath = info.absoluteFilePath();
    entry.name = info.completeBaseName();
    entry.category = parts.isEmpty() || cleanRelative == QStringLiteral(".")
        ? QStringLiteral("未分类") : parts.first();
    entry.subcategory = parts.size() > 1 ? parts.mid(1).join('/') : QString();
    entry.sizeBytes = info.size();
    entry.modifiedAt = info.lastModified();
    entry.kind = suffix == QStringLiteral("pcd") ? WorkpieceKind::Pcd : WorkpieceKind::Stl;
    entry.weldSidecarPath = weldSidecarPath(entry.filePath);
    entry.hasWeldSidecar = QFileInfo::exists(entry.weldSidecarPath);
    if (entry.hasWeldSidecar) {
        QVector<WeldSeam> seams;
        if (loadWeldSidecar(entry.weldSidecarPath, seams)) entry.weldCount = seams.size();
    }
    return entry;
}

QString WorkpieceDataService::weldSidecarPath(const QString &workpiecePath) const
{
    const QFileInfo info(workpiecePath);
    QString stem = info.completeBaseName();
    if (stem.endsWith(QStringLiteral(".sampled"), Qt::CaseInsensitive)) {
        stem.chop(QStringLiteral(".sampled").size());
    }
    return QDir(info.absolutePath()).filePath(stem + QStringLiteral(".welds.json"));
}

OperationResult WorkpieceDataService::validateWorkpieceName(const QString &name) const
{
    const QString stem = name.trimmed();
    if (stem.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("名称不能为空"));
    }
    static const QRegularExpression invalid(QStringLiteral(R"([<>:"/\\|?*\x00-\x1f])"));
    if (invalid.match(stem).hasMatch()) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("名称含非法字符 < > : \" / \\ | ? *"));
    }
    if (stem.endsWith('.') || stem.endsWith(' ')
        || stem == QStringLiteral(".") || stem == QStringLiteral("..")) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("名称不能以空格或句点结尾"));
    }
    static const QSet<QString> reserved{
        QStringLiteral("CON"), QStringLiteral("PRN"), QStringLiteral("AUX"),
        QStringLiteral("NUL"), QStringLiteral("COM1"), QStringLiteral("COM2"),
        QStringLiteral("COM3"), QStringLiteral("COM4"), QStringLiteral("COM5"),
        QStringLiteral("COM6"), QStringLiteral("COM7"), QStringLiteral("COM8"),
        QStringLiteral("COM9"), QStringLiteral("LPT1"), QStringLiteral("LPT2"),
        QStringLiteral("LPT3"), QStringLiteral("LPT4"), QStringLiteral("LPT5"),
        QStringLiteral("LPT6"), QStringLiteral("LPT7"), QStringLiteral("LPT8"),
        QStringLiteral("LPT9")};
    if (reserved.contains(stem.section('.', 0, 0).toUpper())) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("名称是系统保留名称"));
    }
    return OperationResult::success();
}

OperationResult WorkpieceDataService::importWorkpiece(
    const QString &sourcePath,
    const QDir &catalogRoot,
    const QString &category,
    const QString &subcategory,
    QString &importedPath,
    const CancellationToken &token) const
{
    importedPath.clear();
    if (token.isCancellationRequested()) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("工件导入已取消"));
    }
    const QFileInfo source(sourcePath);
    if (!source.isFile()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("导入文件不存在：%1").arg(sourcePath));
    }
    const QString suffix = source.suffix().toLower();
    if (suffix != QStringLiteral("stl") && suffix != QStringLiteral("pcd")) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("仅支持导入 .stl / .pcd 文件"));
    }
    OperationResult result = validateWorkpieceName(source.completeBaseName());
    if (!result) return result;
    result = validateCatalogSubpath(category, subcategory);
    if (!result) return result;

    QDir destinationRoot(catalogRoot.absolutePath());
    QStringList subpath;
    if (!category.trimmed().isEmpty() && category != QStringLiteral("未分类")) {
        subpath.append(category.trimmed());
        if (!subcategory.trimmed().isEmpty()) {
            subpath.append(subcategory.split('/', Qt::SkipEmptyParts));
        }
    }
    const QString relativeDirectory = subpath.join('/');
    if (!relativeDirectory.isEmpty() && !destinationRoot.mkpath(relativeDirectory)) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("无法创建工件分类目录"));
    }
    const QDir destinationDirectory(relativeDirectory.isEmpty()
                                        ? destinationRoot.absolutePath()
                                        : destinationRoot.filePath(relativeDirectory));

    const QString stem = source.completeBaseName();
    QString destinationPath = destinationDirectory.filePath(
        QStringLiteral("%1.%2").arg(stem, suffix));
    int counter = 1;
    while (QFileInfo::exists(destinationPath)) {
        destinationPath = destinationDirectory.filePath(
            QStringLiteral("%1_%2.%3").arg(stem).arg(counter++).arg(suffix));
    }

    result = copyFileAtomically(source.absoluteFilePath(), destinationPath, token);
    if (!result) return result;

    const QString sourceSidecar = weldSidecarPath(source.absoluteFilePath());
    const QString destinationSidecar = weldSidecarPath(destinationPath);
    if (QFileInfo(sourceSidecar).isFile()) {
        result = copyFileAtomically(sourceSidecar, destinationSidecar, token);
        if (!result) {
            QFile::remove(destinationPath);
            QFile::remove(destinationSidecar);
            return result;
        }
    }

    importedPath = QFileInfo(destinationPath).absoluteFilePath();
    return OperationResult::success(
        QStringLiteral("工件导入成功"),
        {{QStringLiteral("path"), importedPath},
         {QStringLiteral("sidecarCopied"), QFileInfo(sourceSidecar).isFile()}});
}

OperationResult WorkpieceDataService::renameWorkpiece(const QString &workpiecePath,
                                                      const QString &newName,
                                                      QString &renamedPath) const
{
    renamedPath.clear();
    OperationResult result = validateWorkpieceName(newName);
    if (!result) return result;
    const QFileInfo source(workpiecePath);
    if (!source.isFile()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("工件文件不存在：%1").arg(workpiecePath));
    }
    if (!hasWritePermission(source) || !source.isWritable()) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("工件文件为只读，无法重命名"));
    }
    const QString destinationPath = source.dir().filePath(
        QStringLiteral("%1.%2").arg(newName.trimmed(), source.suffix()));
#ifdef Q_OS_WIN
    const bool unchanged = QFileInfo(destinationPath).absoluteFilePath().compare(
                               source.absoluteFilePath(), Qt::CaseInsensitive) == 0;
#else
    const bool unchanged = QFileInfo(destinationPath).absoluteFilePath()
                           == source.absoluteFilePath();
#endif
    if (unchanged) {
        renamedPath = source.absoluteFilePath();
        return OperationResult::success(QStringLiteral("工件名称未变化"),
                                        {{QStringLiteral("path"), renamedPath}});
    }
    if (QFileInfo::exists(destinationPath)) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("已存在同名工件：%1").arg(QFileInfo(destinationPath).fileName()));
    }

    const QString sourceSidecar = weldSidecarPath(source.absoluteFilePath());
    const QString destinationSidecar = weldSidecarPath(destinationPath);
    if (QFileInfo(sourceSidecar).isFile()) {
        const QFileInfo sidecar(sourceSidecar);
        if (!hasWritePermission(sidecar) || !sidecar.isWritable()) {
            return OperationResult::failure(ErrorCode::IoError,
                                            QStringLiteral("关联焊缝文件为只读，无法重命名"));
        }
        if (QFileInfo::exists(destinationSidecar)) {
            return OperationResult::failure(
                ErrorCode::InvalidArgument,
                QStringLiteral("已存在同名焊缝文件：%1")
                    .arg(QFileInfo(destinationSidecar).fileName()));
        }
    }

    if (!QFile::rename(source.absoluteFilePath(), destinationPath)) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("重命名工件文件失败"));
    }
    if (QFileInfo(sourceSidecar).isFile()
        && !QFile::rename(sourceSidecar, destinationSidecar)) {
        QFile::rename(destinationPath, source.absoluteFilePath());
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("重命名关联焊缝文件失败"));
    }

    renamedPath = QFileInfo(destinationPath).absoluteFilePath();
    return OperationResult::success(QStringLiteral("工件重命名成功"),
                                    {{QStringLiteral("path"), renamedPath}});
}

OperationResult WorkpieceDataService::deleteWorkpiece(const QString &workpiecePath) const
{
    const QFileInfo workpiece(workpiecePath);
    if (!workpiece.isFile()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("工件文件不存在：%1").arg(workpiecePath));
    }
    if (!hasWritePermission(workpiece) || !workpiece.isWritable()) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("工件文件为只读，无法删除"));
    }
    const QString sidecarPath = weldSidecarPath(workpiece.absoluteFilePath());
    const QFileInfo sidecar(sidecarPath);
    if (sidecar.isFile() && (!hasWritePermission(sidecar) || !sidecar.isWritable())) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("关联焊缝文件为只读，无法删除"));
    }
    if (!QFile::remove(workpiece.absoluteFilePath())) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("删除工件文件失败"));
    }
    if (sidecar.isFile() && !QFile::remove(sidecarPath)) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("删除关联焊缝文件失败"));
    }
    return OperationResult::success(QStringLiteral("工件删除成功"),
                                    {{QStringLiteral("path"), workpiece.absoluteFilePath()}});
}

OperationResult WorkpieceDataService::loadWeldSidecar(const QString &path, QVector<WeldSeam> &seams) const
{
    seams.clear();
    QJsonObject root;
    OperationResult result = readJsonObject(path, root);
    if (!result) return result;
    if (!root.value(QStringLiteral("welds")).isArray()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("welds 必须是数组"),
                                        {{QStringLiteral("field"), QStringLiteral("welds")}});
    }
    const QString unit = root.value(QStringLiteral("unit")).toString(QStringLiteral("mm")).toLower();
    const QJsonArray welds = root.value(QStringLiteral("welds")).toArray();
    for (int index = 0; index < welds.size(); ++index) {
        if (!welds[index].isObject()) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("welds[%1] 必须是对象").arg(index));
        }
        const QJsonObject object = welds[index].toObject();
        WeldSeam seam;
        result = requiredString(object, QStringLiteral("weld_id"), seam.id);
        if (!result) return result;
        if (!object.value(QStringLiteral("polyline_points_cad")).isArray()
            || object.value(QStringLiteral("polyline_points_cad")).toArray().size() < 2) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("焊缝 %1 至少需要两个 polyline_points_cad 点").arg(seam.id));
        }
        const QJsonArray points = object.value(QStringLiteral("polyline_points_cad")).toArray();
        for (int pointIndex = 0; pointIndex < points.size(); ++pointIndex) {
            QVector3D point;
            if (!parseVector3(points[pointIndex], point)) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("焊缝 %1 的点 %2 必须是三个有限数值")
                                                    .arg(seam.id).arg(pointIndex));
            }
            seam.points.append(point);
        }
        const QString status = object.value(QStringLiteral("status")).toString().trimmed();
        seam.label = status.isEmpty() ? seam.id : QStringLiteral("%1 (%2)").arg(seam.id, status);
        seam.unit = unit;
        seam.faceNormalA = optionalVector3(object, QStringLiteral("face_normal_a"));
        seam.faceNormalB = optionalVector3(object, QStringLiteral("face_normal_b"));
        seam.bisectorNormal45Deg = optionalVector3(object, QStringLiteral("bisector_normal_45deg"));
        seams.append(seam);
    }
    if (seams.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidFormat, QStringLiteral("welds 不能为空"));
    }
    return OperationResult::success({}, {{QStringLiteral("count"), seams.size()},
                                         {QStringLiteral("unit"), unit}});
}

OperationResult WorkpieceDataService::loadPoseResult(const QString &path, WorkpiecePoseResult &pose) const
{
    QJsonObject root;
    OperationResult result = readJsonObject(path, root);
    if (!result) return result;
    if (!root.value(QStringLiteral("schema_version")).isDouble()
        || root.value(QStringLiteral("schema_version")).toInt() != 1) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("仅支持 pose schema_version=1"));
    }
    pose = {};
    result = requiredString(root, QStringLiteral("workpiece_id"), pose.workpieceId);
    if (!result) return result;
    result = requiredString(root, QStringLiteral("workpiece_name"), pose.workpieceName);
    if (!result) return result;
    result = requiredString(root, QStringLiteral("frame"), pose.frame);
    if (!result) return result;
    if (pose.frame != QStringLiteral("camera") && pose.frame != QStringLiteral("robot_base")) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("frame 必须是 camera 或 robot_base"));
    }
    QString stlPath;
    result = requiredString(root, QStringLiteral("stl_path"), stlPath);
    if (!result) return result;
    QFileInfo stlInfo(stlPath);
    if (stlInfo.isRelative()) stlInfo = QFileInfo(QFileInfo(path).absoluteDir(), stlPath);
    if (!stlInfo.isFile()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("位姿引用的 STL 不存在：%1").arg(stlInfo.absoluteFilePath()));
    }
    pose.stlPath = stlInfo.absoluteFilePath();
    result = parseMatrix4(root.value(QStringLiteral("transform_4x4")), pose.transform,
                          QStringLiteral("transform_4x4"));
    if (!result) return result;
    if (!parseVector3(root.value(QStringLiteral("pos_mm")), pose.positionMillimeters)) {
        return OperationResult::failure(ErrorCode::InvalidFormat, QStringLiteral("pos_mm 必须是三个有限数值"));
    }
    if (!root.value(QStringLiteral("quat_wxyz")).isArray()
        || root.value(QStringLiteral("quat_wxyz")).toArray().size() != 4) {
        return OperationResult::failure(ErrorCode::InvalidFormat, QStringLiteral("quat_wxyz 必须有四个数"));
    }
    const QJsonArray quaternion = root.value(QStringLiteral("quat_wxyz")).toArray();
    for (const QJsonValue value : quaternion) {
        if (!finiteNumber(value)) return OperationResult::failure(ErrorCode::InvalidFormat,
                                                                  QStringLiteral("quat_wxyz 必须是有限数值"));
    }
    pose.quaternionWxyz = QQuaternion(float(quaternion[0].toDouble()), float(quaternion[1].toDouble()),
                                     float(quaternion[2].toDouble()), float(quaternion[3].toDouble())).normalized();

    if (!root.value(QStringLiteral("registration")).isObject()) {
        return OperationResult::failure(ErrorCode::InvalidFormat, QStringLiteral("registration 必须是对象"));
    }
    const QJsonObject registration = root.value(QStringLiteral("registration")).toObject();
    result = requiredString(registration, QStringLiteral("coarse_method"), pose.registration.coarseMethod);
    if (!result) return result;
    result = requiredString(registration, QStringLiteral("fine_method"), pose.registration.fineMethod);
    if (!result) return result;
    const QStringList numberFields{QStringLiteral("fitness"), QStringLiteral("rmse_mm"),
                                   QStringLiteral("source_point_count"), QStringLiteral("sampled_stl_point_count"),
                                   QStringLiteral("duration_ms")};
    for (const QString &field : numberFields) {
        if (!finiteNumber(registration.value(field))) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("registration.%1 必须是有限数值").arg(field));
        }
    }
    pose.registration.fitness = registration.value(QStringLiteral("fitness")).toDouble();
    pose.registration.rmseMillimeters = registration.value(QStringLiteral("rmse_mm")).toDouble();
    pose.registration.sourcePointCount = registration.value(QStringLiteral("source_point_count")).toInt();
    pose.registration.sampledStlPointCount = registration.value(QStringLiteral("sampled_stl_point_count")).toInt();
    pose.registration.durationMilliseconds = registration.value(QStringLiteral("duration_ms")).toInt();

    if (root.contains(QStringLiteral("capture_tcp_xyzrpy_mm_deg"))) {
        const QJsonArray tcp = root.value(QStringLiteral("capture_tcp_xyzrpy_mm_deg")).toArray();
        if (tcp.size() != 6) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("capture_tcp_xyzrpy_mm_deg 必须有六个数"));
        }
        std::array<double, 6> values{};
        for (int index = 0; index < 6; ++index) {
            if (!finiteNumber(tcp[index])) return OperationResult::failure(ErrorCode::InvalidFormat,
                                                                           QStringLiteral("capture TCP 必须是有限数值"));
            values[size_t(index)] = tcp[index].toDouble();
        }
        pose.captureTcpMillimetersDegrees = values;
    }
    if (root.value(QStringLiteral("simulation")).isObject()) {
        const QJsonValue enabled = root.value(QStringLiteral("simulation")).toObject()
                                       .value(QStringLiteral("collision_enabled"));
        if (!enabled.isUndefined() && !enabled.isBool()) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("simulation.collision_enabled 必须是布尔值"));
        }
        if (enabled.isBool()) pose.collisionEnabled = enabled.toBool();
    }
    return OperationResult::success();
}

OperationResult WorkpieceDataService::loadOverlayConfig(const QString &path,
                                                        PointCloudOverlayConfig &config) const
{
    config = {};
    if (!QFileInfo::exists(path)) return OperationResult::success(QStringLiteral("使用默认叠加配置"));
    QJsonObject root;
    OperationResult result = readJsonObject(path, root);
    if (!result) return result;
    config.cameraFlipX = root.value(QStringLiteral("camera_flip_x")).toBool(false);
    config.cameraFlipY = root.value(QStringLiteral("camera_flip_y")).toBool(false);
    config.cameraFlipZ = root.value(QStringLiteral("camera_flip_z")).toBool(false);
    config.flipX = root.value(QStringLiteral("flip_x")).toBool(false);
    config.flipY = root.value(QStringLiteral("flip_y")).toBool(false);
    config.flipZ = root.value(QStringLiteral("flip_z")).toBool(false);
    if (root.contains(QStringLiteral("offset_m"))
        && !parseVector3(root.value(QStringLiteral("offset_m")), config.offsetMeters)) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("offset_m 必须是三个有限数值"));
    }
    if (root.contains(QStringLiteral("sim_from_base"))) {
        QMatrix4x4 matrix;
        result = parseMatrix4(root.value(QStringLiteral("sim_from_base")), matrix,
                              QStringLiteral("sim_from_base"));
        if (!result) return result;
        config.simulationFromRobotBase = matrix;
    }
    const QJsonValue yaw = root.value(QStringLiteral("local_yaw_deg"));
    if (!yaw.isUndefined() && !finiteNumber(yaw)) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("local_yaw_deg 必须是有限数值"));
    }
    config.localYawDegrees = float(yaw.toDouble(0.0));
    config.usePcdColor = root.value(QStringLiteral("use_pcd_color")).toBool(true);
    if (root.contains(QStringLiteral("point_color_rgb"))) {
        QVector3D color;
        if (!parseVector3(root.value(QStringLiteral("point_color_rgb")), color)) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("point_color_rgb 必须是三个有限数值"));
        }
        config.pointColor = QColor(qBound(0, qRound(color.x()), 255),
                                   qBound(0, qRound(color.y()), 255),
                                   qBound(0, qRound(color.z()), 255));
    }
    return OperationResult::success();
}

} // namespace newvisi
