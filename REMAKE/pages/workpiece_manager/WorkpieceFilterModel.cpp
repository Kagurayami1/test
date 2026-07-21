#include "pages/workpiece_manager/WorkpieceFilterModel.h"

#include "pages/workpiece_manager/WorkpieceCatalogModel.h"

namespace newvisi {

WorkpieceFilterModel::WorkpieceFilterModel(QObject *parent)
    : QSortFilterProxyModel(parent)
{
    setDynamicSortFilter(true);
    setSortCaseSensitivity(Qt::CaseInsensitive);
}

void WorkpieceFilterModel::setSearchQuery(const QString &query)
{
    const QString normalized = query.trimmed();
    if (m_searchQuery == normalized) return;
    beginFilterChange();
    m_searchQuery = normalized;
    endFilterChange(QSortFilterProxyModel::Direction::Rows);
}

void WorkpieceFilterModel::setCategoryFilter(const QString &name,
                                             const QString &parentName,
                                             int level)
{
    const QString nextName = level < 0 ? QString() : name;
    const QString nextParent = level < 0 ? QString() : parentName;
    const int nextLevel = level < 0 ? -1 : level;
    if (m_categoryName == nextName && m_categoryParent == nextParent
        && m_categoryLevel == nextLevel) {
        return;
    }
    beginFilterChange();
    m_categoryName = nextName;
    m_categoryParent = nextParent;
    m_categoryLevel = nextLevel;
    endFilterChange(QSortFilterProxyModel::Direction::Rows);
}

bool WorkpieceFilterModel::filterAcceptsRow(int sourceRow,
                                            const QModelIndex &sourceParent) const
{
    const QModelIndex sourceIndex = sourceModel()->index(sourceRow, 0, sourceParent);
    if (!sourceIndex.isValid()) return false;

    const QString category = sourceIndex.data(WorkpieceCatalogModel::CategoryRole).toString();
    const QString subcategory = sourceIndex.data(WorkpieceCatalogModel::SubcategoryRole).toString();
    if (m_categoryLevel == 0 && category != m_categoryName) return false;
    if (m_categoryLevel == 1
        && (category != m_categoryParent || subcategory != m_categoryName)) {
        return false;
    }

    if (m_searchQuery.isEmpty()) return true;
    const Qt::CaseSensitivity sensitivity = Qt::CaseInsensitive;
    return sourceIndex.data(WorkpieceCatalogModel::NameRole).toString()
               .contains(m_searchQuery, sensitivity)
           || sourceIndex.data(WorkpieceCatalogModel::FileNameRole).toString()
                  .contains(m_searchQuery, sensitivity)
           || category.contains(m_searchQuery, sensitivity)
           || subcategory.contains(m_searchQuery, sensitivity);
}

} // namespace newvisi
