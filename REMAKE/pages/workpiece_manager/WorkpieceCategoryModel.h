#ifndef NEWVISI_WORKPIECECATEGORYMODEL_H
#define NEWVISI_WORKPIECECATEGORYMODEL_H

#include "models/WorkpieceData.h"

#include <QAbstractItemModel>
#include <memory>
#include <vector>

namespace newvisi {

class WorkpieceCategoryModel : public QAbstractItemModel
{
    Q_OBJECT

public:
    enum Role {
        NameRole = Qt::UserRole + 1,
        CountRole,
        LevelRole,
        ParentNameRole
    };
    Q_ENUM(Role)

    explicit WorkpieceCategoryModel(QObject *parent = nullptr);

    QModelIndex index(int row, int column,
                      const QModelIndex &parent = QModelIndex()) const override;
    QModelIndex parent(const QModelIndex &child) const override;
    int rowCount(const QModelIndex &parent = QModelIndex()) const override;
    int columnCount(const QModelIndex &parent = QModelIndex()) const override;
    QVariant data(const QModelIndex &index, int role = Qt::DisplayRole) const override;
    QHash<int, QByteArray> roleNames() const override;

    void rebuild(const QVector<WorkpieceCatalogEntry> &entries);
    QModelIndex indexForFilter(const QString &name, const QString &parentName, int level) const;
    bool containsFilter(const QString &name, const QString &parentName, int level) const;

private:
    struct Node {
        QString name;
        int count = 0;
        int level = 0;
        Node *parent = nullptr;
        std::vector<std::unique_ptr<Node>> children;
    };

    const std::vector<std::unique_ptr<Node>> &childrenFor(const QModelIndex &parent) const;
    int rowOf(const Node *node) const;

    std::vector<std::unique_ptr<Node>> m_roots;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECECATEGORYMODEL_H
