#ifndef NEWVISI_WELDTASKMODEL_H
#define NEWVISI_WELDTASKMODEL_H

#include "models/WeldTaskData.h"

#include <QAbstractTableModel>

namespace newvisi {

class WeldTaskModel : public QAbstractTableModel
{
    Q_OBJECT

public:
    enum Column {
        SelectedColumn = 0,
        SeamIdColumn,
        ProcessNumberColumn,
        ExecutionStatusColumn,
        ColumnCount
    };

    explicit WeldTaskModel(QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = {}) const override;
    int columnCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index, int role = Qt::DisplayRole) const override;
    QVariant headerData(int section,
                        Qt::Orientation orientation,
                        int role = Qt::DisplayRole) const override;
    Qt::ItemFlags flags(const QModelIndex &index) const override;
    bool setData(const QModelIndex &index,
                 const QVariant &value,
                 int role = Qt::EditRole) override;

    void replaceTasks(QVector<WeldTaskRecord> tasks);
    bool selectAll(bool selected);
    void setActiveRow(int row);

    int selectedCount() const;
    int selectedPercent() const;
    bool allSelected() const noexcept;
    int activeRow() const noexcept { return m_activeRow; }
    const QVector<WeldTaskRecord> &tasks() const noexcept { return m_tasks; }

    static QStringList processOptions();

signals:
    void summaryChanged();
    void activeRowChanged(int row);

private:
    QVector<WeldTaskRecord> m_tasks;
    int m_activeRow = -1;
};

} // namespace newvisi

#endif // NEWVISI_WELDTASKMODEL_H
