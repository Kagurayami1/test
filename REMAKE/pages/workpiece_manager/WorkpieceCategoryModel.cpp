#include "pages/workpiece_manager/WorkpieceCategoryModel.h"

#include <QHash>
#include <algorithm>

namespace newvisi {
namespace {

struct CategoryCounts
{
    int total = 0;
    QHash<QString, int> subcategories;
};

template<typename Mapping>
QStringList sortedNames(const Mapping &mapping)
{
    QStringList names = mapping.keys();
    std::sort(names.begin(), names.end(), [&mapping](const QString &left, const QString &right) {
        const int leftCount = mapping.value(left).total;
        const int rightCount = mapping.value(right).total;
        return leftCount == rightCount
            ? QString::localeAwareCompare(left, right) < 0 : leftCount > rightCount;
    });
    return names;
}

QStringList sortedSubcategoryNames(const QHash<QString, int> &mapping)
{
    QStringList names = mapping.keys();
    std::sort(names.begin(), names.end(), [&mapping](const QString &left, const QString &right) {
        const int leftCount = mapping.value(left);
        const int rightCount = mapping.value(right);
        return leftCount == rightCount
            ? QString::localeAwareCompare(left, right) < 0 : leftCount > rightCount;
    });
    return names;
}

} // namespace

WorkpieceCategoryModel::WorkpieceCategoryModel(QObject *parent)
    : QAbstractItemModel(parent)
{
}

QModelIndex WorkpieceCategoryModel::index(int row, int column, const QModelIndex &parentIndex) const
{
    if (row < 0 || column < 0 || column >= columnCount(parentIndex)) return {};
    const auto &children = childrenFor(parentIndex);
    if (row >= int(children.size())) return {};
    return createIndex(row, column, children.at(size_t(row)).get());
}

QModelIndex WorkpieceCategoryModel::parent(const QModelIndex &child) const
{
    if (!child.isValid()) return {};
    const auto *node = static_cast<const Node *>(child.internalPointer());
    if (!node || !node->parent) return {};
    return createIndex(rowOf(node->parent), 0, node->parent);
}

int WorkpieceCategoryModel::rowCount(const QModelIndex &parentIndex) const
{
    if (parentIndex.column() > 0) return 0;
    return int(childrenFor(parentIndex).size());
}

int WorkpieceCategoryModel::columnCount(const QModelIndex &) const
{
    return 2;
}

QVariant WorkpieceCategoryModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid()) return {};
    const auto *node = static_cast<const Node *>(index.internalPointer());
    if (!node) return {};

    if (role == Qt::DisplayRole) {
        return index.column() == 0 ? QVariant(node->name) : QVariant(node->count);
    }
    if (role == Qt::TextAlignmentRole && index.column() == 1) {
        return int(Qt::AlignHCenter | Qt::AlignVCenter);
    }
    switch (role) {
    case NameRole: return node->name;
    case CountRole: return node->count;
    case LevelRole: return node->level;
    case ParentNameRole: return node->parent ? node->parent->name : QString();
    default: return {};
    }
}

QHash<int, QByteArray> WorkpieceCategoryModel::roleNames() const
{
    return {{NameRole, "name"}, {CountRole, "count"}, {LevelRole, "level"},
            {ParentNameRole, "parentName"}};
}

void WorkpieceCategoryModel::rebuild(const QVector<WorkpieceCatalogEntry> &entries)
{
    QHash<QString, CategoryCounts> counts;
    for (const WorkpieceCatalogEntry &entry : entries) {
        CategoryCounts &category = counts[entry.category];
        ++category.total;
        if (!entry.subcategory.isEmpty()) ++category.subcategories[entry.subcategory];
    }

    beginResetModel();
    m_roots.clear();

    auto all = std::make_unique<Node>();
    all->name = QStringLiteral("全部工件");
    all->count = entries.size();
    all->level = -1;
    m_roots.push_back(std::move(all));

    for (const QString &categoryName : sortedNames(counts)) {
        auto category = std::make_unique<Node>();
        category->name = categoryName;
        category->count = counts.value(categoryName).total;
        category->level = 0;
        for (const QString &subcategoryName
             : sortedSubcategoryNames(counts.value(categoryName).subcategories)) {
            auto subcategory = std::make_unique<Node>();
            subcategory->name = subcategoryName;
            subcategory->count = counts.value(categoryName).subcategories.value(subcategoryName);
            subcategory->level = 1;
            subcategory->parent = category.get();
            category->children.push_back(std::move(subcategory));
        }
        m_roots.push_back(std::move(category));
    }
    endResetModel();
}

QModelIndex WorkpieceCategoryModel::indexForFilter(const QString &name,
                                                   const QString &parentName,
                                                   int level) const
{
    if (level < 0 || name.isEmpty()) return index(0, 0);
    for (int row = 1; row < int(m_roots.size()); ++row) {
        const Node *category = m_roots.at(size_t(row)).get();
        if (level == 0 && category->name == name) return index(row, 0);
        if (level == 1 && category->name == parentName) {
            const QModelIndex categoryIndex = index(row, 0);
            for (int childRow = 0; childRow < int(category->children.size()); ++childRow) {
                if (category->children.at(size_t(childRow))->name == name) {
                    return index(childRow, 0, categoryIndex);
                }
            }
        }
    }
    return {};
}

bool WorkpieceCategoryModel::containsFilter(const QString &name,
                                            const QString &parentName,
                                            int level) const
{
    return indexForFilter(name, parentName, level).isValid();
}

const std::vector<std::unique_ptr<WorkpieceCategoryModel::Node>> &
WorkpieceCategoryModel::childrenFor(const QModelIndex &parentIndex) const
{
    if (!parentIndex.isValid()) return m_roots;
    const auto *node = static_cast<const Node *>(parentIndex.internalPointer());
    return node->children;
}

int WorkpieceCategoryModel::rowOf(const Node *node) const
{
    const auto &siblings = node->parent ? node->parent->children : m_roots;
    for (int row = 0; row < int(siblings.size()); ++row) {
        if (siblings.at(size_t(row)).get() == node) return row;
    }
    return -1;
}

} // namespace newvisi
