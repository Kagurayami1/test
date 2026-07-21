#include "pages/task_execution/WeldTaskModel.h"

#include <QBrush>
#include <QColor>

#include <utility>

namespace newvisi {

WeldTaskModel::WeldTaskModel(QObject *parent)
    : QAbstractTableModel(parent)
{
}

int WeldTaskModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : m_tasks.size();
}

int WeldTaskModel::columnCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : ColumnCount;
}

QVariant WeldTaskModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_tasks.size()
        || index.column() < 0 || index.column() >= ColumnCount) {
        return {};
    }
    const WeldTaskRecord &task = m_tasks.at(index.row());
    if (role == Qt::CheckStateRole && index.column() == SelectedColumn) {
        return task.selected ? Qt::Checked : Qt::Unchecked;
    }
    if (role == Qt::DisplayRole || role == Qt::EditRole) {
        switch (index.column()) {
        case SelectedColumn: return {};
        case SeamIdColumn: return task.seamId;
        case ProcessNumberColumn: return task.processNumber;
        case ExecutionStatusColumn: return task.executionStatus;
        }
    }
    if (role == Qt::ForegroundRole && index.column() == ExecutionStatusColumn) {
        if (task.executionStatus == QStringLiteral("执行中")) {
            return QBrush(QColor(QStringLiteral("#1177bb")));
        }
        if (task.executionStatus == QStringLiteral("已完成")) {
            return QBrush(QColor(QStringLiteral("#4CAF50")));
        }
        if (task.executionStatus == QStringLiteral("异常")) {
            return QBrush(QColor(QStringLiteral("#F44336")));
        }
        return QBrush(QColor(QStringLiteral("#999999")));
    }
    if (role == Qt::TextAlignmentRole) {
        return static_cast<int>(Qt::AlignLeft | Qt::AlignVCenter);
    }
    return {};
}

QVariant WeldTaskModel::headerData(int section,
                                   Qt::Orientation orientation,
                                   int role) const
{
    if (orientation != Qt::Horizontal || role != Qt::DisplayRole) {
        return QAbstractTableModel::headerData(section, orientation, role);
    }
    switch (section) {
    case SelectedColumn: return QStringLiteral("选择");
    case SeamIdColumn: return QStringLiteral("编号");
    case ProcessNumberColumn: return QStringLiteral("工艺/类型");
    case ExecutionStatusColumn: return QStringLiteral("状态");
    }
    return {};
}

Qt::ItemFlags WeldTaskModel::flags(const QModelIndex &index) const
{
    if (!index.isValid()) return Qt::NoItemFlags;
    Qt::ItemFlags result = Qt::ItemIsEnabled | Qt::ItemIsSelectable;
    if (index.column() == SelectedColumn) result |= Qt::ItemIsUserCheckable;
    if (index.column() == ProcessNumberColumn) result |= Qt::ItemIsEditable;
    return result;
}

bool WeldTaskModel::setData(const QModelIndex &index,
                            const QVariant &value,
                            int role)
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_tasks.size()) {
        return false;
    }
    WeldTaskRecord &task = m_tasks[index.row()];
    if (index.column() == SelectedColumn && role == Qt::CheckStateRole) {
        const bool selected = value.toInt() == Qt::Checked;
        if (task.selected == selected) return true;
        task.selected = selected;
        emit dataChanged(index, index, {Qt::CheckStateRole});
        emit summaryChanged();
        return true;
    }
    if (index.column() == ProcessNumberColumn && role == Qt::EditRole) {
        const QString processNumber = value.toString().trimmed();
        if (!processOptions().contains(processNumber) || task.processNumber == processNumber) {
            return task.processNumber == processNumber;
        }
        task.processNumber = processNumber;
        emit dataChanged(index, index, {Qt::DisplayRole, Qt::EditRole});
        return true;
    }
    return false;
}

void WeldTaskModel::replaceTasks(QVector<WeldTaskRecord> tasks)
{
    beginResetModel();
    m_tasks = std::move(tasks);
    m_activeRow = m_tasks.isEmpty() ? -1 : 0;
    endResetModel();
    emit summaryChanged();
}

bool WeldTaskModel::selectAll(bool selected)
{
    if (m_tasks.isEmpty()) return false;
    bool changed = false;
    for (WeldTaskRecord &task : m_tasks) {
        if (task.selected != selected) {
            task.selected = selected;
            changed = true;
        }
    }
    if (changed) {
        emit dataChanged(index(0, SelectedColumn),
                         index(m_tasks.size() - 1, SelectedColumn),
                         {Qt::CheckStateRole});
        emit summaryChanged();
    }
    return changed;
}

void WeldTaskModel::setActiveRow(int row)
{
    if (row < 0 || row >= m_tasks.size() || row == m_activeRow) return;
    m_activeRow = row;
    emit activeRowChanged(m_activeRow);
}

int WeldTaskModel::selectedCount() const
{
    int selected = 0;
    for (const WeldTaskRecord &task : m_tasks) {
        if (task.selected) ++selected;
    }
    return selected;
}

int WeldTaskModel::selectedPercent() const
{
    return m_tasks.isEmpty() ? 0 : selectedCount() * 100 / m_tasks.size();
}

bool WeldTaskModel::allSelected() const noexcept
{
    return !m_tasks.isEmpty() && selectedCount() == m_tasks.size();
}

QStringList WeldTaskModel::processOptions()
{
    return {QStringLiteral("WPS-001"),
            QStringLiteral("WPS-002"),
            QStringLiteral("WPS-003"),
            QStringLiteral("WPS-004"),
            QStringLiteral("WPS-005")};
}

} // namespace newvisi
