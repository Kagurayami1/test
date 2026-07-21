#ifndef NEWVISI_WORKPIECECATALOGMODEL_H
#define NEWVISI_WORKPIECECATALOGMODEL_H

#include "models/WorkpieceData.h"

#include <QAbstractListModel>
#include <QHash>
#include <QImage>

namespace newvisi {

class WorkpieceCatalogModel : public QAbstractListModel
{
    Q_OBJECT

public:
    enum Role {
        NameRole = Qt::UserRole + 1,
        FilePathRole,
        FileNameRole,
        FormatLabelRole,
        CategoryRole,
        SubcategoryRole,
        CategoryLabelRole,
        SizeLabelRole,
        ModifiedLabelRole,
        MetaRole,
        KindRole,
        HasWeldSidecarRole,
        WeldSidecarNameRole,
        WeldCountRole,
        ThumbnailRole,
        ThumbnailStateRole
    };
    Q_ENUM(Role)

    explicit WorkpieceCatalogModel(QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = QModelIndex()) const override;
    QVariant data(const QModelIndex &index, int role = Qt::DisplayRole) const override;
    QHash<int, QByteArray> roleNames() const override;

    void setEntries(QVector<WorkpieceCatalogEntry> entries);
    void setThumbnailLoading(const QString &path);
    void setThumbnail(const QString &path, const QImage &image);
    void setThumbnailFailed(const QString &path);
    QImage thumbnailForPath(const QString &path) const;
    QString thumbnailStateForPath(const QString &path) const;
    const WorkpieceCatalogEntry *entryAt(int row) const;
    int rowForPath(const QString &path) const;
    const QVector<WorkpieceCatalogEntry> &entries() const noexcept { return m_entries; }

    static QString kindLabel(WorkpieceKind kind);
    static QString sizeLabel(qint64 bytes);
    static QString categoryLabel(const WorkpieceCatalogEntry &entry);
    static QString modifiedLabel(const WorkpieceCatalogEntry &entry);
    static QString metaLabel(const WorkpieceCatalogEntry &entry);

private:
    QString pathKey(const QString &path) const;
    void setThumbnailState(const QString &path, const QString &state, const QImage &image = {});

    QVector<WorkpieceCatalogEntry> m_entries;
    QHash<QString, QImage> m_thumbnails;
    QHash<QString, QString> m_thumbnailStates;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECECATALOGMODEL_H
