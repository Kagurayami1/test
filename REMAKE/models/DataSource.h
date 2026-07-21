#ifndef NEWVISI_DATASOURCE_H
#define NEWVISI_DATASOURCE_H

#include <QString>

namespace newvisi {

enum class DataSourceKind { Demo, Memory, File, Production };

struct DataSourceInfo
{
    DataSourceKind kind = DataSourceKind::Memory;
    QString id;
    QString label;
    bool readOnly = false;

    bool isDemo() const noexcept { return kind == DataSourceKind::Demo; }
    bool isProduction() const noexcept { return kind == DataSourceKind::Production; }
};

inline QString dataSourceKindName(DataSourceKind kind)
{
    switch (kind) {
    case DataSourceKind::Demo: return QStringLiteral("demo");
    case DataSourceKind::Memory: return QStringLiteral("memory");
    case DataSourceKind::File: return QStringLiteral("file");
    case DataSourceKind::Production: return QStringLiteral("production");
    }
    return QStringLiteral("unknown");
}

} // namespace newvisi

#endif // NEWVISI_DATASOURCE_H
