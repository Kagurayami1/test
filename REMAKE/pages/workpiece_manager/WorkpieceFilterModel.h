#ifndef NEWVISI_WORKPIECEFILTERMODEL_H
#define NEWVISI_WORKPIECEFILTERMODEL_H

#include <QSortFilterProxyModel>

namespace newvisi {

class WorkpieceFilterModel : public QSortFilterProxyModel
{
    Q_OBJECT

public:
    explicit WorkpieceFilterModel(QObject *parent = nullptr);

    void setSearchQuery(const QString &query);
    void setCategoryFilter(const QString &name, const QString &parentName, int level);

    QString searchQuery() const { return m_searchQuery; }
    QString categoryName() const { return m_categoryName; }
    QString categoryParent() const { return m_categoryParent; }
    int categoryLevel() const noexcept { return m_categoryLevel; }

protected:
    bool filterAcceptsRow(int sourceRow, const QModelIndex &sourceParent) const override;

private:
    QString m_searchQuery;
    QString m_categoryName;
    QString m_categoryParent;
    int m_categoryLevel = -1;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEFILTERMODEL_H
