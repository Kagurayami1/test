#include "services/WeldTaskService.h"

#include "services/WorkpieceDataService.h"

#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSet>

#include <utility>

namespace newvisi {
namespace {

OperationResult requiredString(const QJsonObject &object,
                               const QString &field,
                               QString &value)
{
    if (!object.value(field).isString()) {
        return OperationResult::failure(
            ErrorCode::InvalidFormat,
            QStringLiteral("任务数据字段 %1 必须是字符串").arg(field),
            {{QStringLiteral("field"), field}});
    }
    value = object.value(field).toString().trimmed();
    if (value.isEmpty()) {
        return OperationResult::failure(
            ErrorCode::InvalidFormat,
            QStringLiteral("任务数据字段 %1 不能为空").arg(field),
            {{QStringLiteral("field"), field}});
    }
    return OperationResult::success();
}

} // namespace

WeldTaskService::WeldTaskService(QString defaultDatasetPath)
    : m_defaultDatasetPath(std::move(defaultDatasetPath))
{
}

OperationResult WeldTaskService::loadDefault(WeldTaskDataset &dataset) const
{
    if (m_defaultDatasetPath.trimmed().isEmpty()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("未配置默认焊缝任务数据源"));
    }
    return loadJsonDataset(m_defaultDatasetPath, dataset);
}

OperationResult WeldTaskService::loadJsonDataset(const QString &path,
                                                 WeldTaskDataset &dataset) const
{
    dataset = {};
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("无法读取焊缝任务数据：%1").arg(path));
    }
    QJsonParseError error;
    const QJsonDocument document = QJsonDocument::fromJson(file.readAll(), &error);
    if (error.error != QJsonParseError::NoError || !document.isObject()) {
        return OperationResult::failure(
            ErrorCode::InvalidFormat,
            QStringLiteral("焊缝任务 JSON 格式错误：%1").arg(error.errorString()),
            {{QStringLiteral("path"), path},
             {QStringLiteral("offset"), error.offset}});
    }

    const QJsonObject root = document.object();
    if (root.value(QStringLiteral("schema_version")).toInt(-1) != 1) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("焊缝任务 schema_version 必须为 1"));
    }
    OperationResult result = requiredString(root, QStringLiteral("workpiece"), dataset.workpiece);
    if (!result) return result;
    result = requiredString(root, QStringLiteral("seam_group"), dataset.seamGroup);
    if (!result) return result;
    if (!root.value(QStringLiteral("tasks")).isArray()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("焊缝任务 tasks 必须是数组"));
    }

    const QString sourceKind = root.value(QStringLiteral("data_source"))
                                   .toString(QStringLiteral("file"))
                                   .trimmed()
                                   .toLower();
    dataset.source = sourceKind == QStringLiteral("demo")
        ? DataSourceInfo{DataSourceKind::Demo, path, QStringLiteral("演示任务"), true}
        : DataSourceInfo{DataSourceKind::File, path, QStringLiteral("任务文件"), true};

    QSet<QString> seamIds;
    const QJsonArray tasks = root.value(QStringLiteral("tasks")).toArray();
    dataset.tasks.reserve(tasks.size());
    for (int index = 0; index < tasks.size(); ++index) {
        if (!tasks.at(index).isObject()) {
            return OperationResult::failure(
                ErrorCode::InvalidFormat,
                QStringLiteral("tasks[%1] 必须是对象").arg(index));
        }
        const QJsonObject object = tasks.at(index).toObject();
        WeldTaskRecord task;
        result = requiredString(object, QStringLiteral("seam_id"), task.seamId);
        if (!result) return result;
        if (seamIds.contains(task.seamId)) {
            return OperationResult::failure(
                ErrorCode::InvalidFormat,
                QStringLiteral("焊缝编号重复：%1").arg(task.seamId));
        }
        seamIds.insert(task.seamId);
        result = requiredString(object, QStringLiteral("status"), task.executionStatus);
        if (!result) return result;
        result = requiredString(object, QStringLiteral("process_no"), task.processNumber);
        if (!result) return result;
        if (!object.value(QStringLiteral("selected")).isBool()) {
            return OperationResult::failure(
                ErrorCode::InvalidFormat,
                QStringLiteral("任务 %1 的 selected 必须是布尔值").arg(task.seamId));
        }
        task.selected = object.value(QStringLiteral("selected")).toBool();
        dataset.tasks.append(task);
    }
    return OperationResult::success(
        {},
        {{QStringLiteral("count"), dataset.tasks.size()},
         {QStringLiteral("source"), dataSourceKindName(dataset.source.kind)}});
}

OperationResult WeldTaskService::loadForWorkpiece(const QString &workpiecePath,
                                                  const QString &seamGroup,
                                                  WeldTaskDataset &dataset) const
{
    dataset = {};
    const QFileInfo workpieceInfo(workpiecePath);
    if (workpiecePath.trimmed().isEmpty() || !workpieceInfo.isFile()) {
        return OperationResult::failure(
            ErrorCode::NotFound,
            QStringLiteral("工件文件不存在：%1").arg(workpiecePath));
    }

    WorkpieceDataService workpieces;
    QVector<WeldSeam> seams;
    const QString sidecarPath = workpieces.weldSidecarPath(workpiecePath);
    const OperationResult result = workpieces.loadWeldSidecar(sidecarPath, seams);
    if (!result) return result;

    dataset.workpiece = workpieceInfo.completeBaseName();
    dataset.seamGroup = seamGroup.trimmed().isEmpty()
        ? QStringLiteral("未分组") : seamGroup.trimmed();
    dataset.source = {DataSourceKind::File, sidecarPath, QStringLiteral("工件焊缝文件"), true};
    dataset.tasks.reserve(seams.size());
    for (int index = 0; index < seams.size(); ++index) {
        dataset.tasks.append({seams.at(index).id,
                              index == 0,
                              QStringLiteral("待执行"),
                              QStringLiteral("WPS-001")});
    }
    return OperationResult::success(
        {},
        {{QStringLiteral("count"), dataset.tasks.size()},
         {QStringLiteral("sidecarPath"), sidecarPath}});
}

} // namespace newvisi
