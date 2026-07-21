#include "services/GeometryService.h"

#include <QBuffer>
#include <QDataStream>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QHash>
#include <QPainter>
#include <QRegularExpression>
#include <QtEndian>
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <limits>

namespace newvisi {
namespace {

QHash<QString, QStringList> parsePcdHeader(const QByteArray &header)
{
    QHash<QString, QStringList> result;
    const QStringList lines = QString::fromUtf8(header).split(QRegularExpression(QStringLiteral("[\\r\\n]+")),
                                                               Qt::SkipEmptyParts);
    for (const QString &line : lines) {
        const QString trimmed = line.trimmed();
        if (trimmed.isEmpty() || trimmed.startsWith('#')) continue;
        const QStringList parts = trimmed.split(QRegularExpression(QStringLiteral("\\s+")), Qt::SkipEmptyParts);
        if (parts.size() > 1) result.insert(parts.first().toUpper(), parts.mid(1));
    }
    return result;
}

QColor colorFromPacked(quint32 packed)
{
    return QColor(int((packed >> 16U) & 0xffU), int((packed >> 8U) & 0xffU), int(packed & 0xffU));
}

bool nextAsciiToken(const char *&cursor, const char *lineEnd,
                    const char *&tokenBegin, const char *&tokenEnd)
{
    while (cursor < lineEnd && (*cursor == ' ' || *cursor == '\t' || *cursor == '\r')) {
        ++cursor;
    }
    if (cursor >= lineEnd) return false;
    tokenBegin = cursor;
    while (cursor < lineEnd && *cursor != ' ' && *cursor != '\t' && *cursor != '\r') {
        ++cursor;
    }
    tokenEnd = cursor;
    return tokenEnd > tokenBegin;
}

bool asciiFloat(const char *begin, const char *end, float &value)
{
    char *parsedEnd = nullptr;
    value = std::strtof(begin, &parsedEnd);
    return parsedEnd == end && qIsFinite(value);
}

quint32 asciiPackedColor(const char *begin, const char *end, QChar type)
{
    if (type == QLatin1Char('F')) {
        float value = 0.0F;
        if (!asciiFloat(begin, end, value)) return 0;
        quint32 packed = 0;
        std::memcpy(&packed, &value, sizeof(packed));
        return packed;
    }
    char *parsedEnd = nullptr;
    const unsigned long value = std::strtoul(begin, &parsedEnd, 10);
    return parsedEnd == end ? quint32(value) : 0;
}

QChar firstChar(const QString &text, QChar fallback = QLatin1Char('F'))
{
    return text.isEmpty() ? fallback : text.front();
}

double binaryNumber(const char *data, int size, QChar type, bool &ok)
{
    ok = true;
    if (type == QLatin1Char('F') && size == 4) {
        quint32 bits = qFromLittleEndian<quint32>(reinterpret_cast<const uchar *>(data));
        float value = 0.0F;
        std::memcpy(&value, &bits, sizeof(value));
        return value;
    }
    if (type == QLatin1Char('F') && size == 8) {
        quint64 bits = qFromLittleEndian<quint64>(reinterpret_cast<const uchar *>(data));
        double value = 0.0;
        std::memcpy(&value, &bits, sizeof(value));
        return value;
    }
    if (type == QLatin1Char('I')) {
        if (size == 1) return *reinterpret_cast<const qint8 *>(data);
        if (size == 2) return qFromLittleEndian<qint16>(reinterpret_cast<const uchar *>(data));
        if (size == 4) return qFromLittleEndian<qint32>(reinterpret_cast<const uchar *>(data));
    }
    if (type == QLatin1Char('U')) {
        if (size == 1) return *reinterpret_cast<const quint8 *>(data);
        if (size == 2) return qFromLittleEndian<quint16>(reinterpret_cast<const uchar *>(data));
        if (size == 4) return qFromLittleEndian<quint32>(reinterpret_cast<const uchar *>(data));
    }
    ok = false;
    return 0.0;
}

void updateBounds(const QVector3D &point, QVector3D &minimum, QVector3D &maximum)
{
    minimum.setX(qMin(minimum.x(), point.x()));
    minimum.setY(qMin(minimum.y(), point.y()));
    minimum.setZ(qMin(minimum.z(), point.z()));
    maximum.setX(qMax(maximum.x(), point.x()));
    maximum.setY(qMax(maximum.y(), point.y()));
    maximum.setZ(qMax(maximum.z(), point.z()));
}

} // namespace

OperationResult GeometryService::loadPcd(const QString &path, PointCloudData &cloud, int maxPoints,
                                         const CancellationToken &token) const
{
    cloud = {};
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("无法读取 PCD：%1").arg(file.errorString()));
    }
    const QByteArray data = file.readAll();
    int dataLineStart = data.indexOf("\nDATA ");
    dataLineStart = dataLineStart < 0 ? (data.startsWith("DATA ") ? 0 : -1) : dataLineStart + 1;
    if (dataLineStart < 0) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("PCD 缺少 DATA 行"));
    }
    const int headerEnd = data.indexOf('\n', dataLineStart);
    if (headerEnd < 0) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("PCD DATA 行被截断"));
    }
    const QHash<QString, QStringList> header = parsePcdHeader(data.left(headerEnd + 1));
    const QStringList fields = header.value(QStringLiteral("FIELDS"), header.value(QStringLiteral("FIELD")));
    if (!fields.contains(QStringLiteral("x")) || !fields.contains(QStringLiteral("y"))
        || !fields.contains(QStringLiteral("z"))) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("PCD FIELDS 必须包含 x y z"));
    }
    const QString dataKind = header.value(QStringLiteral("DATA")).value(0).toLower();
    const int declaredPoints = header.value(QStringLiteral("POINTS"),
                                            header.value(QStringLiteral("WIDTH"), {QStringLiteral("0")}))
                                   .value(0).toInt();
    const int cap = qMax(0, maxPoints);
    const int stride = cap > 0 && declaredPoints > cap
                           ? qMax(1, int(std::ceil(double(declaredPoints) / cap))) : 1;
    const int xIndex = fields.indexOf(QStringLiteral("x"));
    const int yIndex = fields.indexOf(QStringLiteral("y"));
    const int zIndex = fields.indexOf(QStringLiteral("z"));
    const int rgbIndex = fields.indexOf(QStringLiteral("rgb"));
    const int rgbaIndex = fields.indexOf(QStringLiteral("rgba"));
    const int colorIndex = rgbIndex >= 0 ? rgbIndex : rgbaIndex;

    if (dataKind == QStringLiteral("ascii")) {
        const int reserveCount = declaredPoints > 0
            ? (cap > 0 ? qMin(cap, declaredPoints) : declaredPoints)
            : cap;
        if (reserveCount > 0) {
            cloud.points.reserve(reserveCount);
            if (colorIndex >= 0) cloud.colors.reserve(reserveCount);
        }
        const QStringList types = header.value(QStringLiteral("TYPE"));
        const QChar colorType = firstChar(types.value(colorIndex, QStringLiteral("F")));
        const char *cursor = data.constData() + headerEnd + 1;
        const char *dataEnd = data.constData() + data.size();
        int sourceIndex = 0;
        while (cursor < dataEnd) {
            const char *lineEnd = static_cast<const char *>(
                std::memchr(cursor, '\n', size_t(dataEnd - cursor)));
            if (!lineEnd) lineEnd = dataEnd;
            const char *lineCursor = cursor;
            while (lineCursor < lineEnd
                   && (*lineCursor == ' ' || *lineCursor == '\t' || *lineCursor == '\r')) {
                ++lineCursor;
            }
            cursor = lineEnd < dataEnd ? lineEnd + 1 : dataEnd;
            if (lineCursor >= lineEnd) continue;
            if ((sourceIndex & 0x3ff) == 0 && token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled,
                                                QStringLiteral("PCD 读取已取消"));
            }
            if ((sourceIndex++ % stride) != 0) continue;

            float x = 0.0F;
            float y = 0.0F;
            float z = 0.0F;
            quint32 packed = 0;
            bool xOk = false;
            bool yOk = false;
            bool zOk = false;
            bool columnsComplete = true;
            for (int fieldIndex = 0; fieldIndex < fields.size(); ++fieldIndex) {
                const char *tokenBegin = nullptr;
                const char *tokenEnd = nullptr;
                if (!nextAsciiToken(lineCursor, lineEnd, tokenBegin, tokenEnd)) {
                    columnsComplete = false;
                    break;
                }
                if (fieldIndex == xIndex) xOk = asciiFloat(tokenBegin, tokenEnd, x);
                else if (fieldIndex == yIndex) yOk = asciiFloat(tokenBegin, tokenEnd, y);
                else if (fieldIndex == zIndex) zOk = asciiFloat(tokenBegin, tokenEnd, z);
                else if (fieldIndex == colorIndex) {
                    packed = asciiPackedColor(tokenBegin, tokenEnd, colorType);
                }
            }
            if (!columnsComplete) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("PCD ASCII 数据列数不足"));
            }
            if (!xOk || !yOk || !zOk) continue;
            cloud.points.append(QVector3D(x, y, z));
            if (colorIndex >= 0) cloud.colors.append(colorFromPacked(packed));
            if (cap > 0 && cloud.points.size() >= cap) break;
        }
    } else if (dataKind == QStringLiteral("binary")) {
        const QStringList sizesText = header.value(QStringLiteral("SIZE"));
        const QStringList types = header.value(QStringLiteral("TYPE"));
        const QStringList counts = header.value(QStringLiteral("COUNT"));
        if (sizesText.size() != fields.size() || types.size() != fields.size()) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("PCD binary 的 SIZE/TYPE 与 FIELDS 数量不一致"));
        }
        QVector<int> offsets;
        QVector<int> sizes;
        int recordSize = 0;
        for (int index = 0; index < fields.size(); ++index) {
            if (!counts.isEmpty() && counts.value(index).toInt() != 1) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("暂不支持 PCD COUNT != 1"));
            }
            offsets.append(recordSize);
            sizes.append(sizesText[index].toInt());
            recordSize += sizes.last();
        }
        const QByteArray payload = data.mid(headerEnd + 1);
        const int available = recordSize > 0 ? payload.size() / recordSize : 0;
        const int total = declaredPoints > 0 ? qMin(declaredPoints, available) : available;
        for (int index = 0; index < total; index += stride) {
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("PCD 读取已取消"));
            }
            const char *record = payload.constData() + index * recordSize;
            bool xOk = false, yOk = false, zOk = false;
            const double x = binaryNumber(record + offsets[xIndex], sizes[xIndex], firstChar(types[xIndex]), xOk);
            const double y = binaryNumber(record + offsets[yIndex], sizes[yIndex], firstChar(types[yIndex]), yOk);
            const double z = binaryNumber(record + offsets[zIndex], sizes[zIndex], firstChar(types[zIndex]), zOk);
            if (!xOk || !yOk || !zOk || !qIsFinite(x) || !qIsFinite(y) || !qIsFinite(z)) continue;
            cloud.points.append(QVector3D(float(x), float(y), float(z)));
            if (colorIndex >= 0) {
                bool colorOk = false;
                const double raw = binaryNumber(record + offsets[colorIndex], sizes[colorIndex],
                                                firstChar(types[colorIndex]), colorOk);
                quint32 packed = 0;
                if (firstChar(types[colorIndex]) == QLatin1Char('F') && sizes[colorIndex] == 4) {
                    packed = qFromLittleEndian<quint32>(reinterpret_cast<const uchar *>(record + offsets[colorIndex]));
                } else if (colorOk) {
                    packed = quint32(raw);
                }
                cloud.colors.append(colorFromPacked(packed));
            }
            if (cap > 0 && cloud.points.size() >= cap) break;
        }
    } else {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("不支持 PCD DATA %1").arg(dataKind));
    }

    if (cloud.points.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("PCD 没有可用的有限点"));
    }
    if (!cloud.colors.isEmpty() && cloud.colors.size() != cloud.points.size()) cloud.colors.clear();
    return OperationResult::success({}, {{QStringLiteral("pointCount"), cloud.points.size()},
                                         {QStringLiteral("dataKind"), dataKind}});
}

OperationResult GeometryService::loadStl(const QString &path, MeshData &mesh,
                                         const CancellationToken &token) const
{
    mesh = {};
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("无法读取 STL：%1").arg(file.errorString()));
    }
    const QByteArray data = file.readAll();
    bool binary = false;
    quint32 triangleCount = 0;
    if (data.size() >= 84) {
        triangleCount = qFromLittleEndian<quint32>(reinterpret_cast<const uchar *>(data.constData() + 80));
        binary = quint64(84) + quint64(triangleCount) * 50ULL <= quint64(data.size());
    }
    const float highest = std::numeric_limits<float>::max();
    QVector3D minimum(highest, highest, highest);
    QVector3D maximum(-highest, -highest, -highest);

    if (binary) {
        QBuffer buffer;
        buffer.setData(data);
        buffer.open(QIODevice::ReadOnly);
        buffer.seek(84);
        QDataStream stream(&buffer);
        stream.setByteOrder(QDataStream::LittleEndian);
        stream.setFloatingPointPrecision(QDataStream::SinglePrecision);
        mesh.triangles.reserve(int(triangleCount));
        for (quint32 index = 0; index < triangleCount; ++index) {
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("STL 读取已取消"));
            }
            Triangle triangle;
            float nx = 0.0F, ny = 0.0F, nz = 0.0F;
            float ax = 0.0F, ay = 0.0F, az = 0.0F;
            float bx = 0.0F, by = 0.0F, bz = 0.0F;
            float cx = 0.0F, cy = 0.0F, cz = 0.0F;
            stream >> nx >> ny >> nz;
            stream >> ax >> ay >> az;
            stream >> bx >> by >> bz;
            stream >> cx >> cy >> cz;
            triangle.normal = QVector3D(nx, ny, nz);
            triangle.a = QVector3D(ax, ay, az);
            triangle.b = QVector3D(bx, by, bz);
            triangle.c = QVector3D(cx, cy, cz);
            quint16 attribute = 0;
            stream >> attribute;
            Q_UNUSED(attribute)
            if (stream.status() != QDataStream::Ok) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("binary STL 数据被截断"));
            }
            mesh.triangles.append(triangle);
            updateBounds(triangle.a, minimum, maximum);
            updateBounds(triangle.b, minimum, maximum);
            updateBounds(triangle.c, minimum, maximum);
        }
    } else {
        const QString text = QString::fromLatin1(data);
        const QRegularExpression vertexExpression(
            QStringLiteral("\\bvertex\\s+([-+0-9.eE]+)\\s+([-+0-9.eE]+)\\s+([-+0-9.eE]+)"));
        QRegularExpressionMatchIterator iterator = vertexExpression.globalMatch(text);
        QVector<QVector3D> vertices;
        while (iterator.hasNext()) {
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("STL 读取已取消"));
            }
            const QRegularExpressionMatch match = iterator.next();
            bool xOk = false, yOk = false, zOk = false;
            const float x = match.captured(1).toFloat(&xOk);
            const float y = match.captured(2).toFloat(&yOk);
            const float z = match.captured(3).toFloat(&zOk);
            if (!xOk || !yOk || !zOk) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("ASCII STL vertex 数值无效"));
            }
            vertices.append(QVector3D(x, y, z));
        }
        if (vertices.size() % 3 != 0) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("ASCII STL vertex 数量不是 3 的倍数"));
        }
        for (int index = 0; index < vertices.size(); index += 3) {
            Triangle triangle;
            triangle.a = vertices[index];
            triangle.b = vertices[index + 1];
            triangle.c = vertices[index + 2];
            triangle.normal = QVector3D::crossProduct(triangle.b - triangle.a,
                                                      triangle.c - triangle.a).normalized();
            mesh.triangles.append(triangle);
            updateBounds(triangle.a, minimum, maximum);
            updateBounds(triangle.b, minimum, maximum);
            updateBounds(triangle.c, minimum, maximum);
        }
    }
    if (mesh.triangles.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidFormat, QStringLiteral("STL 不含三角面"));
    }
    mesh.boundsMin = minimum;
    mesh.boundsMax = maximum;
    return OperationResult::success({}, {{QStringLiteral("triangleCount"), mesh.triangles.size()},
                                         {QStringLiteral("encoding"), binary ? QStringLiteral("binary")
                                                                            : QStringLiteral("ascii")}});
}

OperationResult GeometryService::alignStlMeshToReference(
    const QString &stlPath, MeshData &mesh, const QVector<WeldSeam> &welds,
    const CancellationToken &token) const
{
    if (mesh.triangles.isEmpty()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("STL 网格为空，无法对齐"));
    }

    QVector3D referenceMinimum;
    QString alignmentSource;
    bool hasReference = false;
    const QFileInfo stlInfo(stlPath);
    QString stem = stlInfo.completeBaseName();
    if (stem.endsWith(QStringLiteral(".sampled"), Qt::CaseInsensitive)) {
        stem.chop(QStringLiteral(".sampled").size());
    }
    const QDir directory = stlInfo.dir();
    const QStringList pcdNames = {
        stem + QStringLiteral(".sampled.pcd"), stem + QStringLiteral(".pcd")};
    for (const QString &name : pcdNames) {
        const QString candidate = directory.filePath(name);
        if (!QFileInfo::exists(candidate)) continue;
        PointCloudData cloud;
        const OperationResult pcdResult = loadPcd(candidate, cloud, 80000, token);
        if (!pcdResult && pcdResult.code == ErrorCode::Cancelled) return pcdResult;
        if (!pcdResult || cloud.points.isEmpty()) continue;
        referenceMinimum = cloud.points.first();
        for (const QVector3D &point : std::as_const(cloud.points)) {
            referenceMinimum.setX(qMin(referenceMinimum.x(), point.x()));
            referenceMinimum.setY(qMin(referenceMinimum.y(), point.y()));
            referenceMinimum.setZ(qMin(referenceMinimum.z(), point.z()));
        }
        alignmentSource = QFileInfo(candidate).fileName();
        hasReference = true;
        break;
    }

    if (!hasReference) {
        for (const WeldSeam &seam : welds) {
            for (const QVector3D &point : seam.points) {
                if (!hasReference) {
                    referenceMinimum = point;
                    hasReference = true;
                } else {
                    referenceMinimum.setX(qMin(referenceMinimum.x(), point.x()));
                    referenceMinimum.setY(qMin(referenceMinimum.y(), point.y()));
                    referenceMinimum.setZ(qMin(referenceMinimum.z(), point.z()));
                }
            }
        }
        if (hasReference) {
            alignmentSource = stlInfo.completeBaseName() + QStringLiteral(".welds.json");
        }
    }

    if (!hasReference) {
        return OperationResult::success(
            {}, {{QStringLiteral("alignmentSource"), QStringLiteral("none")}});
    }
    const QVector3D translation = referenceMinimum - mesh.boundsMin;
    if (!qIsFinite(translation.x()) || !qIsFinite(translation.y())
        || !qIsFinite(translation.z())) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("STL 对齐偏移无效"));
    }
    for (Triangle &triangle : mesh.triangles) {
        triangle.a += translation;
        triangle.b += translation;
        triangle.c += translation;
    }
    mesh.boundsMin += translation;
    mesh.boundsMax += translation;
    return OperationResult::success(
        {}, {{QStringLiteral("alignmentSource"), alignmentSource},
             {QStringLiteral("translationX"), translation.x()},
             {QStringLiteral("translationY"), translation.y()},
             {QStringLiteral("translationZ"), translation.z()}});
}

QImage GeometryService::createThumbnail(const MeshData &mesh, const QSize &size) const
{
    QImage image(size.expandedTo(QSize(1, 1)), QImage::Format_ARGB32_Premultiplied);
    image.fill(QColor(QStringLiteral("#0b0f14")));
    if (mesh.triangles.isEmpty()) return image;

    const QVector3D viewDirection = QVector3D(1.0F, 1.0F, 1.0F).normalized();
    const QVector3D right = QVector3D::crossProduct(
                                QVector3D(0.0F, 0.0F, 1.0F), viewDirection)
                                .normalized();
    const QVector3D up = QVector3D::crossProduct(viewDirection, right).normalized();
    const QVector3D boundsCenter = (mesh.boundsMin + mesh.boundsMax) * 0.5F;
    auto projectedPoint = [&](const QVector3D &point) {
        const QVector3D relative = point - boundsCenter;
        return QPointF(QVector3D::dotProduct(relative, right),
                       -QVector3D::dotProduct(relative, up));
    };

    float minimumX = std::numeric_limits<float>::max();
    float maximumX = -minimumX;
    float minimumY = minimumX;
    float maximumY = -minimumX;
    for (const Triangle &triangle : mesh.triangles) {
        for (const QVector3D &point : {triangle.a, triangle.b, triangle.c}) {
            const QPointF projected = projectedPoint(point);
            minimumX = qMin(minimumX, float(projected.x()));
            maximumX = qMax(maximumX, float(projected.x()));
            minimumY = qMin(minimumY, float(projected.y()));
            maximumY = qMax(maximumY, float(projected.y()));
        }
    }
    const float projectedWidth = qMax(1.0e-6F, maximumX - minimumX);
    const float projectedHeight = qMax(1.0e-6F, maximumY - minimumY);
    const float scale = 0.82F * qMin(float(image.width()) / projectedWidth,
                                    float(image.height()) / projectedHeight);
    const QPointF center(image.width() / 2.0, image.height() / 2.0);
    auto project = [&](const QVector3D &point) {
        const QPointF projected = projectedPoint(point);
        return QPointF(center.x() + projected.x() * scale,
                       center.y() + projected.y() * scale);
    };

    struct ProjectedTriangle {
        QPolygonF polygon;
        float depth = 0.0F;
        QColor color;
    };
    QVector<ProjectedTriangle> projectedTriangles;
    projectedTriangles.reserve(mesh.triangles.size());
    const QVector3D lightDirection = QVector3D(-0.4F, -0.6F, 1.0F).normalized();
    const QColor baseColor(QStringLiteral("#8fa8bc"));
    for (const Triangle &triangle : mesh.triangles) {
        QVector3D normal = triangle.normal;
        if (qFuzzyIsNull(normal.lengthSquared())) {
            normal = QVector3D::crossProduct(triangle.b - triangle.a,
                                             triangle.c - triangle.a).normalized();
        }
        const float lighting = qAbs(QVector3D::dotProduct(normal, lightDirection));
        const float shade = 0.64F + 0.36F * lighting;
        ProjectedTriangle projectedTriangle;
        projectedTriangle.polygon = QPolygonF(
            {project(triangle.a), project(triangle.b), project(triangle.c)});
        projectedTriangle.depth = QVector3D::dotProduct(
            (triangle.a + triangle.b + triangle.c) / 3.0F, viewDirection);
        projectedTriangle.color = QColor(qRound(baseColor.red() * shade),
                                         qRound(baseColor.green() * shade),
                                         qRound(baseColor.blue() * shade));
        projectedTriangles.append(std::move(projectedTriangle));
    }
    std::sort(projectedTriangles.begin(), projectedTriangles.end(),
              [](const ProjectedTriangle &left, const ProjectedTriangle &right) {
        return left.depth < right.depth;
    });

    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing);
    painter.setPen(Qt::NoPen);
    for (const ProjectedTriangle &triangle : std::as_const(projectedTriangles)) {
        painter.setBrush(triangle.color);
        painter.drawPolygon(triangle.polygon);
    }
    return image;
}

double GeometryService::polylineLength(const QVector<QVector3D> &points) const
{
    double length = 0.0;
    for (int index = 1; index < points.size(); ++index) {
        length += double((points[index] - points[index - 1]).length());
    }
    return length;
}

} // namespace newvisi
