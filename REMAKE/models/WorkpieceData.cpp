#include "models/WorkpieceData.h"

#include <QFileInfo>

namespace newvisi {

QString workpieceKindLabel(WorkpieceKind kind)
{
    return kind == WorkpieceKind::Pcd ? QStringLiteral("点云 PCD") : QStringLiteral("STL");
}

QString workpieceSizeLabel(qint64 bytes)
{
    double value = double(qMax<qint64>(0, bytes));
    const QStringList units = {QStringLiteral("B"), QStringLiteral("KB"),
                               QStringLiteral("MB"), QStringLiteral("GB")};
    for (int unit = 0; unit < units.size(); ++unit) {
        if (value < 1024.0 || unit == units.size() - 1) {
            return unit == 0
                ? QStringLiteral("%1 B").arg(qint64(value))
                : QStringLiteral("%1 %2").arg(value, 0, 'f', 1).arg(units.at(unit));
        }
        value /= 1024.0;
    }
    return QStringLiteral("%1 B").arg(bytes);
}

QString workpieceCategoryLabel(const WorkpieceCatalogEntry &entry)
{
    return entry.subcategory.isEmpty()
        ? entry.category : QStringLiteral("%1 / %2").arg(entry.category, entry.subcategory);
}

QString workpieceModifiedLabel(const WorkpieceCatalogEntry &entry)
{
    return entry.modifiedAt.isValid()
        ? entry.modifiedAt.toString(QStringLiteral("yyyy-MM-dd HH:mm")) : QString();
}

QString workpieceMetaLabel(const WorkpieceCatalogEntry &entry)
{
    return QStringLiteral("%1 - %2 - %3")
        .arg(workpieceKindLabel(entry.kind), workpieceCategoryLabel(entry),
             workpieceSizeLabel(entry.sizeBytes));
}

} // namespace newvisi
