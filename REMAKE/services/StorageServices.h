#ifndef NEWVISI_STORAGESERVICES_H
#define NEWVISI_STORAGESERVICES_H

#include "models/DataSource.h"
#include "models/OperationResult.h"
#include "models/ReportTypes.h"

#include <QVariantMap>

namespace newvisi {

class IParameterStore
{
public:
    virtual ~IParameterStore() = default;
    virtual DataSourceInfo source() const = 0;
    virtual OperationResult load(QVariantMap &values) const = 0;
    virtual OperationResult save(const QVariantMap &values) = 0;
};

class MemoryParameterStore final : public IParameterStore
{
public:
    explicit MemoryParameterStore(DataSourceInfo source = {DataSourceKind::Memory,
                                                           QStringLiteral("memory-parameters"),
                                                           QStringLiteral("内存参数"), false},
                                  QVariantMap initialValues = {});
    DataSourceInfo source() const override { return m_source; }
    OperationResult load(QVariantMap &values) const override;
    OperationResult save(const QVariantMap &values) override;

private:
    DataSourceInfo m_source;
    QVariantMap m_values;
};

class JsonParameterStore final : public IParameterStore
{
public:
    explicit JsonParameterStore(QString path, bool readOnly = false);
    DataSourceInfo source() const override { return m_source; }
    OperationResult load(QVariantMap &values) const override;
    OperationResult save(const QVariantMap &values) override;

private:
    QString m_path;
    DataSourceInfo m_source;
};

class IReportStore
{
public:
    virtual ~IReportStore() = default;
    virtual DataSourceInfo source() const = 0;
    virtual OperationResult query(const QDate &from,
                                  const QDate &to,
                                  QVector<ProductionReportRecord> &records) const = 0;
    virtual OperationResult replace(const QVector<ProductionReportRecord> &records) = 0;
};

class MemoryReportStore final : public IReportStore
{
public:
    explicit MemoryReportStore(DataSourceInfo source = {DataSourceKind::Memory,
                                                        QStringLiteral("memory-reports"),
                                                        QStringLiteral("内存报表"), false},
                               QVector<ProductionReportRecord> records = {});
    DataSourceInfo source() const override { return m_source; }
    OperationResult query(const QDate &from,
                          const QDate &to,
                          QVector<ProductionReportRecord> &records) const override;
    OperationResult replace(const QVector<ProductionReportRecord> &records) override;

private:
    DataSourceInfo m_source;
    QVector<ProductionReportRecord> m_records;
};

class JsonReportStore final : public IReportStore
{
public:
    explicit JsonReportStore(QString path, bool readOnly = false);
    DataSourceInfo source() const override { return m_source; }
    OperationResult query(const QDate &from,
                          const QDate &to,
                          QVector<ProductionReportRecord> &records) const override;
    OperationResult replace(const QVector<ProductionReportRecord> &records) override;

private:
    OperationResult readAll(QVector<ProductionReportRecord> &records) const;
    QString m_path;
    DataSourceInfo m_source;
};

DataSourceInfo demoSource(const QString &id, const QString &label);

} // namespace newvisi

#endif // NEWVISI_STORAGESERVICES_H
