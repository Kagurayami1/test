#include "rendering/SimulationModelService.h"

#include <QFile>
#include <QFileInfo>
#include <QHash>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>
#include <QSet>
#include <QXmlStreamReader>

#include <cmath>
#include <limits>
#include <utility>

namespace newvisi {
namespace {

bool parseVector3(const QString &text, QVector3D &value)
{
    const QStringList parts = text.split(QRegularExpression(QStringLiteral("\\s+")), Qt::SkipEmptyParts);
    if (parts.size() != 3) return false;
    bool xOk = false, yOk = false, zOk = false;
    const float x = parts[0].toFloat(&xOk), y = parts[1].toFloat(&yOk), z = parts[2].toFloat(&zOk);
    if (!xOk || !yOk || !zOk) return false;
    value = QVector3D(x, y, z);
    return true;
}

OperationResult cancelledInspection(const QString &path)
{
    return OperationResult::failure(ErrorCode::Cancelled,
                                    QStringLiteral("MuJoCo XML 检查已取消"),
                                    {{QStringLiteral("path"), path}});
}

OperationResult parseOptionalNonnegativeInt(const QJsonObject &object, const QString &field,
                                            const QString &modelKey, int &value)
{
    if (!object.contains(field)) return OperationResult::success();
    const QJsonValue jsonValue = object.value(field);
    if (!jsonValue.isDouble()) {
        return OperationResult::failure(
            ErrorCode::InvalidFormat,
            QStringLiteral("%1.%2 必须是非负整数").arg(modelKey, field));
    }
    const double number = jsonValue.toDouble(-1.0);
    if (!std::isfinite(number) || number < 0.0 || std::floor(number) != number
        || number > double(std::numeric_limits<int>::max())) {
        return OperationResult::failure(
            ErrorCode::InvalidFormat,
            QStringLiteral("%1.%2 必须是非负整数").arg(modelKey, field));
    }
    value = int(number);
    return OperationResult::success();
}

DataSourceInfo catalogSource(const QString &sourceKind, const QString &manifestPath)
{
    const QString normalized = sourceKind.trimmed().toLower();
    if (normalized == QStringLiteral("demo") || normalized == QStringLiteral("demo-contract")) {
        return {DataSourceKind::Demo, manifestPath, QStringLiteral("演示模型清单"), true};
    }
    if (normalized == QStringLiteral("production")) {
        return {DataSourceKind::Production, manifestPath, QStringLiteral("生产模型清单"), true};
    }
    if (normalized == QStringLiteral("memory")) {
        return {DataSourceKind::Memory, manifestPath, QStringLiteral("内存模型清单"), true};
    }
    return {DataSourceKind::File, manifestPath, QStringLiteral("模型清单"), true};
}

struct ParsedJointRange
{
    double minimum = 0.0;
    double maximum = 0.0;
};

struct DefaultJointClass
{
    QString parentClass;
    std::optional<ParsedJointRange> range;
};

struct JointCandidate
{
    QString name;
    QString className;
    std::optional<ParsedJointRange> explicitRange;
};

struct InspectionAccumulator
{
    QHash<QString, DefaultJointClass> defaultClasses;
    QVector<JointCandidate> joints;
    bool hasFloorPlane = false;
    std::optional<QVector3D> xmlToolSiteMeters;
};

std::optional<ParsedJointRange> parseJointRange(const QString &text,
                                                bool anglesInRadians)
{
    const QStringList values = text.split(
        QRegularExpression(QStringLiteral("\\s+")), Qt::SkipEmptyParts);
    if (values.size() != 2) return std::nullopt;
    bool minimumOk = false;
    bool maximumOk = false;
    double minimum = values[0].toDouble(&minimumOk);
    double maximum = values[1].toDouble(&maximumOk);
    if (!minimumOk || !maximumOk || !std::isfinite(minimum)
        || !std::isfinite(maximum) || minimum > maximum) {
        return std::nullopt;
    }
    if (!anglesInRadians) {
        constexpr double DegreesToRadians = 3.14159265358979323846 / 180.0;
        minimum *= DegreesToRadians;
        maximum *= DegreesToRadians;
    }
    return ParsedJointRange{minimum, maximum};
}

std::optional<ParsedJointRange> resolveDefaultRange(
    const QString &className,
    const QHash<QString, DefaultJointClass> &classes,
    QSet<QString> &visiting)
{
    const auto found = classes.constFind(className);
    if (found == classes.cend() || visiting.contains(className)) return std::nullopt;
    visiting.insert(className);
    if (found->range) return found->range;
    if (found->parentClass == className) return std::nullopt;
    return resolveDefaultRange(found->parentClass, classes, visiting);
}

OperationResult inspectXml(const QString &path, QSet<QString> &visited,
                           InspectionAccumulator &accumulator,
                           const CancellationToken &token,
                           bool inheritedAnglesInRadians = false)
{
    if (token.isCancellationRequested()) return cancelledInspection(path);
    const QString canonical = QFileInfo(path).canonicalFilePath();
    if (canonical.isEmpty()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("MuJoCo XML 不存在：%1").arg(path));
    }
    if (visited.contains(canonical)) return OperationResult::success();
    visited.insert(canonical);
    QFile file(canonical);
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text)) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("无法读取 MuJoCo XML：%1").arg(file.errorString()));
    }
    QXmlStreamReader reader(&file);
    struct IncludeRequest {
        QString fileName;
        bool anglesInRadians = false;
    };
    QVector<IncludeRequest> includes;
    QVector<QString> defaultClassStack;
    QVector<QString> bodyChildClassStack;
    bool anglesInRadians = inheritedAnglesInRadians;
    while (!reader.atEnd()) {
        if (token.isCancellationRequested()) return cancelledInspection(canonical);
        reader.readNext();
        if (reader.isEndElement()) {
            if (reader.name() == QLatin1String("default")
                && !defaultClassStack.isEmpty()) {
                defaultClassStack.removeLast();
            } else if (reader.name() == QLatin1String("body")
                       && !bodyChildClassStack.isEmpty()) {
                bodyChildClassStack.removeLast();
            }
            continue;
        }
        if (!reader.isStartElement()) continue;
        const auto attributes = reader.attributes();
        if (reader.name() == QLatin1String("compiler")) {
            const QString angle = attributes.value(QLatin1String("angle"))
                                      .toString().trimmed().toLower();
            if (!angle.isEmpty()) anglesInRadians = angle == QStringLiteral("radian");
        } else if (reader.name() == QLatin1String("include")) {
            const QString includeFile = attributes.value(QLatin1String("file")).toString();
            if (!includeFile.isEmpty()) includes.append({includeFile, anglesInRadians});
        } else if (reader.name() == QLatin1String("default")) {
            const QString parentClass = defaultClassStack.isEmpty()
                                            ? QString()
                                            : defaultClassStack.constLast();
            QString activeClass = attributes.value(QLatin1String("class"))
                                      .toString().trimmed();
            if (activeClass.isEmpty()) activeClass = parentClass;
            auto found = accumulator.defaultClasses.find(activeClass);
            if (found == accumulator.defaultClasses.end()) {
                accumulator.defaultClasses.insert(
                    activeClass, DefaultJointClass{parentClass, std::nullopt});
            } else if (found->parentClass.isEmpty() && activeClass != parentClass) {
                found->parentClass = parentClass;
            }
            defaultClassStack.append(activeClass);
        } else if (reader.name() == QLatin1String("body")) {
            QString childClass = bodyChildClassStack.isEmpty()
                                     ? QString()
                                     : bodyChildClassStack.constLast();
            const QString declared = attributes.value(QLatin1String("childclass"))
                                         .toString().trimmed();
            if (!declared.isEmpty()) childClass = declared;
            bodyChildClassStack.append(childClass);
        } else if (reader.name() == QLatin1String("joint")) {
            const QString name = attributes.value(QLatin1String("name")).toString();
            const auto range = parseJointRange(
                attributes.value(QLatin1String("range")).toString(),
                anglesInRadians);
            if (!defaultClassStack.isEmpty()) {
                if (range) {
                    accumulator.defaultClasses[defaultClassStack.constLast()].range = range;
                }
            } else if (!name.isEmpty()) {
                const QString type = attributes.value(QLatin1String("type"))
                                         .toString().trimmed().toLower();
                if (type != QStringLiteral("free") && type != QStringLiteral("ball")) {
                    QString className = attributes.value(QLatin1String("class"))
                                            .toString().trimmed();
                    if (className.isEmpty() && !bodyChildClassStack.isEmpty()) {
                        className = bodyChildClassStack.constLast();
                    }
                    accumulator.joints.append({name, className, range});
                }
            }
        } else if (reader.name() == QLatin1String("geom")) {
            if (attributes.value(QLatin1String("type")) == QLatin1String("plane")
                && attributes.value(QLatin1String("name")) == QLatin1String("floor")) {
                accumulator.hasFloorPlane = true;
            }
        } else if (reader.name() == QLatin1String("site")) {
            const QString name = attributes.value(QLatin1String("name")).toString();
            if (name == QStringLiteral("tool_tcp_site") || name == QStringLiteral("attachment_site")) {
                QVector3D position;
                if (parseVector3(attributes.value(QLatin1String("pos")).toString(), position)) {
                    accumulator.xmlToolSiteMeters = position;
                }
            }
        }
    }
    if (token.isCancellationRequested()) return cancelledInspection(canonical);
    if (reader.hasError()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("MuJoCo XML 格式错误：%1").arg(reader.errorString()),
                                        {{QStringLiteral("path"), canonical},
                                         {QStringLiteral("line"), reader.lineNumber()}});
    }
    const QDir directory = QFileInfo(canonical).absoluteDir();
    for (const IncludeRequest &include : includes) {
        if (token.isCancellationRequested()) return cancelledInspection(canonical);
        QFileInfo includeInfo(include.fileName);
        if (includeInfo.isRelative()) includeInfo = QFileInfo(directory, include.fileName);
        const OperationResult result = inspectXml(includeInfo.absoluteFilePath(), visited,
                                                  accumulator, token,
                                                  include.anglesInRadians);
        if (!result) return result;
    }
    return OperationResult::success();
}

} // namespace

OperationResult SimulationModelService::loadCatalog(const QString &manifestPath, const QDir &assetRoot,
                                                    SimulationModelCatalog &catalog) const
{
    catalog = {};
    QFile file(manifestPath);
    if (!file.open(QIODevice::ReadOnly)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("无法读取模型清单：%1").arg(file.errorString()));
    }
    QJsonParseError error;
    const QJsonDocument document = QJsonDocument::fromJson(file.readAll(), &error);
    if (error.error != QJsonParseError::NoError || !document.isObject()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("模型清单 JSON 格式错误：%1").arg(error.errorString()));
    }
    const QJsonObject root = document.object();
    if (!root.value(QStringLiteral("models")).isArray()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("模型清单 models 必须是数组"));
    }
    if (root.contains(QStringLiteral("data_source"))
        && !root.value(QStringLiteral("data_source")).isString()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("模型清单 data_source 必须是字符串"));
    }
    if (root.contains(QStringLiteral("default_model_key"))
        && !root.value(QStringLiteral("default_model_key")).isString()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("模型清单 default_model_key 必须是字符串"));
    }

    SimulationModelCatalog loaded;
    const QString sourceKind = root.value(QStringLiteral("data_source"))
                                   .toString(QStringLiteral("file"));
    loaded.source = catalogSource(sourceKind, manifestPath);
    const QJsonArray entries = root.value(QStringLiteral("models")).toArray();
    loaded.models.reserve(entries.size());
    QSet<QString> keys;
    for (int index = 0; index < entries.size(); ++index) {
        if (!entries[index].isObject()) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("models[%1] 必须是对象").arg(index));
        }
        const QJsonObject object = entries[index].toObject();
        SimulationModelDescriptor model;
        model.key = object.value(QStringLiteral("key")).toString().trimmed();
        model.name = object.value(QStringLiteral("name")).toString().trimmed();
        const QString relativeXml = object.value(QStringLiteral("xml_file")).toString().trimmed();
        model.jointCount = object.value(QStringLiteral("joints")).toInt(-1);
        model.description = object.value(QStringLiteral("description")).toString();
        model.positionActuators = object.value(QStringLiteral("position_actuators")).toBool(true);
        if (model.key.isEmpty() || model.name.isEmpty() || relativeXml.isEmpty() || model.jointCount < 0) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("models[%1] 缺少 key/name/xml_file/joints").arg(index));
        }
        if (QDir::isAbsolutePath(relativeXml) || QDir::cleanPath(relativeXml).startsWith(QStringLiteral(".."))) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("模型路径必须相对 asset root：%1").arg(relativeXml));
        }
        if (keys.contains(model.key)) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("模型 key 重复：%1").arg(model.key));
        }
        keys.insert(model.key);
        model.xmlPath = QFileInfo(assetRoot.filePath(relativeXml)).absoluteFilePath();
        OperationResult offsetResult = parseOptionalNonnegativeInt(
            object, QStringLiteral("qpos_offset"), model.key, model.qposOffset);
        if (!offsetResult) return offsetResult;
        offsetResult = parseOptionalNonnegativeInt(
            object, QStringLiteral("qvel_offset"), model.key, model.qvelOffset);
        if (!offsetResult) return offsetResult;
        if (object.value(QStringLiteral("tool_tcp_m")).isArray()) {
            const QJsonArray tcp = object.value(QStringLiteral("tool_tcp_m")).toArray();
            if (tcp.size() != 3) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("%1.tool_tcp_m 必须有三个数").arg(model.key));
            }
            model.toolTcpMeters = QVector3D(float(tcp[0].toDouble()), float(tcp[1].toDouble()),
                                            float(tcp[2].toDouble()));
        }
        model.source = loaded.source;
        loaded.models.append(model);
    }

    loaded.defaultModelKey = root.value(QStringLiteral("default_model_key"))
                                 .toString()
                                 .trimmed();
    if (loaded.defaultModelKey.isEmpty() && !loaded.models.isEmpty()) {
        loaded.defaultModelKey = loaded.models.first().key;
    }
    if (!loaded.defaultModelKey.isEmpty() && !keys.contains(loaded.defaultModelKey)) {
        return OperationResult::failure(
            ErrorCode::InvalidFormat,
            QStringLiteral("默认模型 key 不在模型清单中：%1").arg(loaded.defaultModelKey));
    }

    catalog = std::move(loaded);
    return OperationResult::success(
        {},
        {{QStringLiteral("count"), catalog.models.size()},
         {QStringLiteral("defaultModelKey"), catalog.defaultModelKey},
         {QStringLiteral("source"), dataSourceKindName(catalog.source.kind)}});
}

OperationResult SimulationModelService::loadManifest(const QString &manifestPath, const QDir &assetRoot,
                                                     QVector<SimulationModelDescriptor> &models) const
{
    models.clear();
    SimulationModelCatalog catalog;
    const OperationResult result = loadCatalog(manifestPath, assetRoot, catalog);
    if (result) models = std::move(catalog.models);
    return result;
}

OperationResult SimulationModelService::inspectModel(const SimulationModelDescriptor &model,
                                                     SimulationModelInspection &inspection,
                                                     const CancellationToken &token) const
{
    inspection = {};
    if (token.isCancellationRequested()) return cancelledInspection(model.xmlPath);
    QSet<QString> visited;
    InspectionAccumulator accumulator;
    OperationResult result = inspectXml(model.xmlPath, visited, accumulator, token);
    if (!result) return result;
    if (token.isCancellationRequested()) return cancelledInspection(model.xmlPath);
    if (accumulator.joints.size() < model.jointCount) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("模型 %1 可控关节不足：清单 %2，XML %3")
                                            .arg(model.key).arg(model.jointCount)
                                            .arg(accumulator.joints.size()));
    }

    SimulationModelInspection inspected;
    inspected.hasFloorPlane = accumulator.hasFloorPlane;
    inspected.xmlToolSiteMeters = accumulator.xmlToolSiteMeters;
    inspected.joints.reserve(model.jointCount);
    for (int index = 0; index < model.jointCount; ++index) {
        if (token.isCancellationRequested()) return cancelledInspection(model.xmlPath);
        const JointCandidate &candidate = accumulator.joints[index];
        std::optional<ParsedJointRange> range = candidate.explicitRange;
        if (!range) {
            QSet<QString> visiting;
            range = resolveDefaultRange(candidate.className,
                                        accumulator.defaultClasses,
                                        visiting);
        }
        if (range) {
            inspected.joints.append(
                {candidate.name, range->minimum, range->maximum});
        } else {
            const double infinity = std::numeric_limits<double>::infinity();
            inspected.joints.append({candidate.name, -infinity, infinity});
        }
    }
    inspection = std::move(inspected);
    return OperationResult::success(
        {}, {{QStringLiteral("jointCount"), inspection.joints.size()},
             {QStringLiteral("xmlJointCount"), accumulator.joints.size()},
             {QStringLiteral("hasFloor"), inspection.hasFloorPlane}});
}

} // namespace newvisi
