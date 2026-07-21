#include "pages/task_execution/SimulationModelListModel.h"

#include <QFileInfo>

#include <utility>

namespace newvisi {

SimulationModelListModel::SimulationModelListModel(QObject *parent)
    : QAbstractListModel(parent)
{
}

int SimulationModelListModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : m_models.size();
}

QVariant SimulationModelListModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.column() != 0) {
        return {};
    }
    const SimulationModelDescriptor *model = modelAt(index.row());
    if (!model) return {};

    switch (role) {
    case Qt::DisplayRole:
    case NameRole:
        return model->name;
    case KeyRole:
        return model->key;
    case DescriptionRole:
        return model->description;
    case XmlPathRole:
        return model->xmlPath;
    case JointCountRole:
        return model->jointCount;
    case AvailableRole:
        return QFileInfo(model->xmlPath).isFile();
    case DataSourceRole:
        return dataSourceKindName(model->source.kind);
    default:
        return {};
    }
}

QHash<int, QByteArray> SimulationModelListModel::roleNames() const
{
    return {{KeyRole, QByteArrayLiteral("key")},
            {NameRole, QByteArrayLiteral("name")},
            {DescriptionRole, QByteArrayLiteral("description")},
            {XmlPathRole, QByteArrayLiteral("xmlPath")},
            {JointCountRole, QByteArrayLiteral("jointCount")},
            {AvailableRole, QByteArrayLiteral("available")},
            {DataSourceRole, QByteArrayLiteral("dataSource")}};
}

void SimulationModelListModel::setModels(QVector<SimulationModelDescriptor> models)
{
    beginResetModel();
    m_models = std::move(models);
    endResetModel();
}

const SimulationModelDescriptor *SimulationModelListModel::modelAt(int row) const noexcept
{
    if (row < 0 || row >= m_models.size()) {
        return nullptr;
    }
    return &m_models.at(row);
}

int SimulationModelListModel::indexOfKey(const QString &key) const
{
    for (int row = 0; row < m_models.size(); ++row) {
        if (m_models.at(row).key == key) {
            return row;
        }
    }
    return -1;
}

void SimulationModelListModel::clear()
{
    if (m_models.isEmpty()) {
        return;
    }
    beginResetModel();
    m_models.clear();
    endResetModel();
}

} // namespace newvisi
