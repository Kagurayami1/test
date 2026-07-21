#include "services/StorageServices.h"

#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSaveFile>

#include <utility>

namespace newvisi {
namespace {

OperationResult readJsonObject(const QString &path, QJsonObject &object)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("无法读取数据文件：%1").arg(path));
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

OperationResult writeJsonObject(const QString &path, const QJsonObject &object)
{
    const QFileInfo info(path);
    if (!QDir().mkpath(info.absolutePath())) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("无法创建数据目录：%1").arg(info.absolutePath()));
    }
    QSaveFile file(path);
    if (!file.open(QIODevice::WriteOnly)) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("无法写入数据文件：%1").arg(path));
    }
    if (file.write(QJsonDocument(object).toJson(QJsonDocument::Indented)) < 0 || !file.commit()) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("数据文件提交失败：%1").arg(path));
    }
    return OperationResult::success();
}

QJsonObject reportToJson(const ProductionReportRecord &record)
{
    return {{QStringLiteral("date"), record.date.toString(Qt::ISODate)},
            {QStringLiteral("workpiece"), record.workpiece},
            {QStringLiteral("planned"), record.planned},
            {QStringLiteral("completed"), record.completed},
            {QStringLiteral("failed"), record.failed},
            {QStringLiteral("duration_minutes"), record.durationMinutes}};
}

OperationResult reportFromJson(const QJsonObject &object, ProductionReportRecord &record, int index)
{
    const QDate date = QDate::fromString(object.value(QStringLiteral("date")).toString(), Qt::ISODate);
    if (!date.isValid() || !object.value(QStringLiteral("workpiece")).isString()
        || !object.value(QStringLiteral("planned")).isDouble()
        || !object.value(QStringLiteral("completed")).isDouble()
        || !object.value(QStringLiteral("failed")).isDouble()
        || !object.value(QStringLiteral("duration_minutes")).isDouble()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("报表记录字段错误"),
                                        {{QStringLiteral("index"), index}});
    }
    record = {date,
              object.value(QStringLiteral("workpiece")).toString(),
              object.value(QStringLiteral("planned")).toInt(),
              object.value(QStringLiteral("completed")).toInt(),
              object.value(QStringLiteral("failed")).toInt(),
              object.value(QStringLiteral("duration_minutes")).toDouble()};
    return OperationResult::success();
}

} // namespace

DataSourceInfo demoSource(const QString &id, const QString &label)
{
    return {DataSourceKind::Demo, id, label, true};
}

MemoryParameterStore::MemoryParameterStore(DataSourceInfo source, QVariantMap initialValues)
    : m_source(std::move(source)), m_values(std::move(initialValues))
{
}

OperationResult MemoryParameterStore::load(QVariantMap &values) const
{
    values = m_values;
    return OperationResult::success();
}

OperationResult MemoryParameterStore::save(const QVariantMap &values)
{
    if (m_source.readOnly) return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("数据源只读"));
    m_values = values;
    return OperationResult::success();
}

JsonParameterStore::JsonParameterStore(QString path, bool readOnly)
    : m_path(std::move(path))
    , m_source{DataSourceKind::File, m_path, QStringLiteral("JSON 参数"), readOnly}
{
}

OperationResult JsonParameterStore::load(QVariantMap &values) const
{
    QJsonObject object;
    const OperationResult result = readJsonObject(m_path, object);
    if (!result) return result;
    if (!object.value(QStringLiteral("values")).isObject()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("参数文件缺少 values 对象"),
                                        {{QStringLiteral("field"), QStringLiteral("values")}});
    }
    values = object.value(QStringLiteral("values")).toObject().toVariantMap();
    return OperationResult::success();
}

OperationResult JsonParameterStore::save(const QVariantMap &values)
{
    if (m_source.readOnly) return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("数据源只读"));
    return writeJsonObject(m_path, {{QStringLiteral("schema_version"), 1},
                                    {QStringLiteral("values"), QJsonObject::fromVariantMap(values)}});
}

MemoryReportStore::MemoryReportStore(DataSourceInfo source, QVector<ProductionReportRecord> records)
    : m_source(std::move(source)), m_records(std::move(records))
{
}

OperationResult MemoryReportStore::query(const QDate &from,
                                          const QDate &to,
                                          QVector<ProductionReportRecord> &records) const
{
    records.clear();
    for (const ProductionReportRecord &record : m_records) {
        if ((!from.isValid() || record.date >= from) && (!to.isValid() || record.date <= to)) records.append(record);
    }
    return OperationResult::success();
}

OperationResult MemoryReportStore::replace(const QVector<ProductionReportRecord> &records)
{
    if (m_source.readOnly) return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("数据源只读"));
    m_records = records;
    return OperationResult::success();
}

JsonReportStore::JsonReportStore(QString path, bool readOnly)
    : m_path(std::move(path))
    , m_source{DataSourceKind::File, m_path, QStringLiteral("JSON 报表"), readOnly}
{
}

OperationResult JsonReportStore::readAll(QVector<ProductionReportRecord> &records) const
{
    QJsonObject object;
    OperationResult result = readJsonObject(m_path, object);
    if (!result) return result;
    if (!object.value(QStringLiteral("records")).isArray()) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("报表文件缺少 records 数组"),
                                        {{QStringLiteral("field"), QStringLiteral("records")}});
    }
    records.clear();
    const QJsonArray array = object.value(QStringLiteral("records")).toArray();
    for (int index = 0; index < array.size(); ++index) {
        if (!array.at(index).isObject()) {
            return OperationResult::failure(ErrorCode::InvalidFormat,
                                            QStringLiteral("报表记录必须是对象"),
                                            {{QStringLiteral("index"), index}});
        }
        ProductionReportRecord record;
        result = reportFromJson(array.at(index).toObject(), record, index);
        if (!result) return result;
        records.append(record);
    }
    return OperationResult::success();
}

OperationResult JsonReportStore::query(const QDate &from,
                                        const QDate &to,
                                        QVector<ProductionReportRecord> &records) const
{
    QVector<ProductionReportRecord> all;
    const OperationResult result = readAll(all);
    if (!result) return result;
    records.clear();
    for (const ProductionReportRecord &record : all) {
        if ((!from.isValid() || record.date >= from) && (!to.isValid() || record.date <= to)) records.append(record);
    }
    return OperationResult::success();
}

OperationResult JsonReportStore::replace(const QVector<ProductionReportRecord> &records)
{
    if (m_source.readOnly) return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("数据源只读"));
    QJsonArray array;
    for (const ProductionReportRecord &record : records) array.append(reportToJson(record));
    return writeJsonObject(m_path, {{QStringLiteral("schema_version"), 1},
                                    {QStringLiteral("records"), array}});
}

} // namespace newvisi
