#include "pages/workpiece_manager/WorkpieceCatalogModel.h"

#include <QDir>
#include <QFileInfo>

namespace newvisi {

WorkpieceCatalogModel::WorkpieceCatalogModel(QObject *parent)
    : QAbstractListModel(parent)
{
}

int WorkpieceCatalogModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : m_entries.size();
}

QVariant WorkpieceCatalogModel::data(const QModelIndex &index, int role) const
{
    const WorkpieceCatalogEntry *entry = entryAt(index.row());
    if (!entry || index.column() != 0) return {};

    switch (role) {
    case Qt::DisplayRole:
    case NameRole: return entry->name;
    case Qt::ToolTipRole:
    case FilePathRole: return entry->filePath;
    case FileNameRole: return QFileInfo(entry->filePath).fileName();
    case FormatLabelRole: return kindLabel(entry->kind);
    case CategoryRole: return entry->category;
    case SubcategoryRole: return entry->subcategory;
    case CategoryLabelRole: return categoryLabel(*entry);
    case SizeLabelRole: return sizeLabel(entry->sizeBytes);
    case ModifiedLabelRole: return modifiedLabel(*entry);
    case MetaRole: return metaLabel(*entry);
    case KindRole: return entry->kind == WorkpieceKind::Pcd
                              ? QStringLiteral("PCD") : QStringLiteral("STL");
    case HasWeldSidecarRole: return entry->hasWeldSidecar;
    case WeldSidecarNameRole:
        return entry->hasWeldSidecar ? QFileInfo(entry->weldSidecarPath).fileName() : QString();
    case WeldCountRole: return entry->weldCount;
    case ThumbnailRole: return m_thumbnails.value(pathKey(entry->filePath));
    case ThumbnailStateRole:
        return entry->kind == WorkpieceKind::Pcd
            ? QStringLiteral("unsupported")
            : m_thumbnailStates.value(pathKey(entry->filePath), QStringLiteral("idle"));
    default: return {};
    }
}

QHash<int, QByteArray> WorkpieceCatalogModel::roleNames() const
{
    return {{NameRole, "name"},
            {FilePathRole, "filePath"},
            {FileNameRole, "fileName"},
            {FormatLabelRole, "formatLabel"},
            {CategoryRole, "category"},
            {SubcategoryRole, "subcategory"},
            {CategoryLabelRole, "categoryLabel"},
            {SizeLabelRole, "sizeLabel"},
            {ModifiedLabelRole, "modifiedLabel"},
            {MetaRole, "meta"},
            {KindRole, "kind"},
            {HasWeldSidecarRole, "hasWeldSidecar"},
            {WeldSidecarNameRole, "weldSidecarName"},
            {WeldCountRole, "weldCount"},
            {ThumbnailRole, "thumbnail"},
            {ThumbnailStateRole, "thumbnailState"}};
}

void WorkpieceCatalogModel::setEntries(QVector<WorkpieceCatalogEntry> entries)
{
    beginResetModel();
    m_entries = std::move(entries);
    m_thumbnails.clear();
    m_thumbnailStates.clear();
    endResetModel();
}

void WorkpieceCatalogModel::setThumbnailLoading(const QString &path)
{
    setThumbnailState(path, QStringLiteral("loading"));
}

void WorkpieceCatalogModel::setThumbnail(const QString &path, const QImage &image)
{
    setThumbnailState(path, QStringLiteral("ready"), image);
}

void WorkpieceCatalogModel::setThumbnailFailed(const QString &path)
{
    setThumbnailState(path, QStringLiteral("failed"));
}

QImage WorkpieceCatalogModel::thumbnailForPath(const QString &path) const
{
    return m_thumbnails.value(pathKey(path));
}

QString WorkpieceCatalogModel::thumbnailStateForPath(const QString &path) const
{
    return m_thumbnailStates.value(pathKey(path), QStringLiteral("idle"));
}

const WorkpieceCatalogEntry *WorkpieceCatalogModel::entryAt(int row) const
{
    return row >= 0 && row < m_entries.size() ? &m_entries.at(row) : nullptr;
}

int WorkpieceCatalogModel::rowForPath(const QString &path) const
{
    const QString cleanPath = QFileInfo(path).absoluteFilePath();
    for (int row = 0; row < m_entries.size(); ++row) {
        const QString candidate = QFileInfo(m_entries.at(row).filePath).absoluteFilePath();
#ifdef Q_OS_WIN
        if (candidate.compare(cleanPath, Qt::CaseInsensitive) == 0) return row;
#else
        if (candidate == cleanPath) return row;
#endif
    }
    return -1;
}

QString WorkpieceCatalogModel::pathKey(const QString &path) const
{
    QString key = QDir::cleanPath(QFileInfo(path).absoluteFilePath());
#ifdef Q_OS_WIN
    key = key.toLower();
#endif
    return key;
}

void WorkpieceCatalogModel::setThumbnailState(const QString &path,
                                              const QString &state,
                                              const QImage &image)
{
    const QString key = pathKey(path);
    const int row = rowForPath(path);
    if (row < 0) return;
    if (image.isNull()) m_thumbnails.remove(key);
    else m_thumbnails.insert(key, image);
    m_thumbnailStates.insert(key, state);
    const QModelIndex changed = index(row, 0);
    emit dataChanged(changed, changed, {ThumbnailRole, ThumbnailStateRole});
}

QString WorkpieceCatalogModel::kindLabel(WorkpieceKind kind)
{
    return workpieceKindLabel(kind);
}

QString WorkpieceCatalogModel::sizeLabel(qint64 bytes)
{
    return workpieceSizeLabel(bytes);
}

QString WorkpieceCatalogModel::categoryLabel(const WorkpieceCatalogEntry &entry)
{
    return workpieceCategoryLabel(entry);
}

QString WorkpieceCatalogModel::modifiedLabel(const WorkpieceCatalogEntry &entry)
{
    return workpieceModifiedLabel(entry);
}

QString WorkpieceCatalogModel::metaLabel(const WorkpieceCatalogEntry &entry)
{
    return workpieceMetaLabel(entry);
}

} // namespace newvisi
