#ifndef NEWVISI_SIMULATIONMODELSERVICE_H
#define NEWVISI_SIMULATIONMODELSERVICE_H

#include "models/CancellationToken.h"
#include "models/DataSource.h"
#include "models/OperationResult.h"

#include <QDir>
#include <QVector>
#include <QVector3D>
#include <optional>

namespace newvisi {

struct JointLimit
{
    QString name;
    double minimumRadians = 0.0;
    double maximumRadians = 0.0;
};

struct SimulationModelDescriptor
{
    QString key;
    QString name;
    QString xmlPath;
    int jointCount = 0;
    QString description;
    bool positionActuators = true;
    int qposOffset = 0;
    int qvelOffset = 0;
    std::optional<QVector3D> toolTcpMeters;
    DataSourceInfo source;
};

struct SimulationModelCatalog
{
    QVector<SimulationModelDescriptor> models;
    QString defaultModelKey;
    DataSourceInfo source;
};

struct SimulationModelInspection
{
    QVector<JointLimit> joints;
    bool hasFloorPlane = false;
    std::optional<QVector3D> xmlToolSiteMeters;
};

class SimulationModelService
{
public:
    OperationResult loadCatalog(const QString &manifestPath, const QDir &assetRoot,
                                SimulationModelCatalog &catalog) const;
    OperationResult loadManifest(const QString &manifestPath, const QDir &assetRoot,
                                 QVector<SimulationModelDescriptor> &models) const;
    OperationResult inspectModel(const SimulationModelDescriptor &model,
                                 SimulationModelInspection &inspection,
                                 const CancellationToken &token = CancellationToken()) const;
};

} // namespace newvisi

#endif // NEWVISI_SIMULATIONMODELSERVICE_H
