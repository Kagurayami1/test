#ifndef NEWVISI_SIMULATIONMODELLISTMODEL_H
#define NEWVISI_SIMULATIONMODELLISTMODEL_H

#include "rendering/SimulationModelService.h"

#include <QAbstractListModel>

namespace newvisi {

class SimulationModelListModel : public QAbstractListModel
{
    Q_OBJECT

public:
    enum Role {
        KeyRole = Qt::UserRole + 1,
        NameRole,
        DescriptionRole,
        XmlPathRole,
        JointCountRole,
        AvailableRole,
        DataSourceRole
    };
    Q_ENUM(Role)

    explicit SimulationModelListModel(QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index,
                  int role = Qt::DisplayRole) const override;
    QHash<int, QByteArray> roleNames() const override;

    void setModels(QVector<SimulationModelDescriptor> models);
    const SimulationModelDescriptor *modelAt(int row) const noexcept;
    int indexOfKey(const QString &key) const;
    void clear();

private:
    QVector<SimulationModelDescriptor> m_models;
};

} // namespace newvisi

#endif // NEWVISI_SIMULATIONMODELLISTMODEL_H
