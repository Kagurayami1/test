#ifndef NEWVISI_SIMULATIONSESSION_H
#define NEWVISI_SIMULATIONSESSION_H

#include "models/GeometryData.h"
#include "models/OperationResult.h"
#include "rendering/MujocoRuntime.h"
#include "rendering/SimulationModelService.h"

namespace newvisi {

enum class SimulationSessionState { Unloaded, OfflineReady, Running, Stopped, Error };

class SimulationSession
{
public:
    explicit SimulationSession(const SimulationModelService &models);

    OperationResult load(const SimulationModelDescriptor &descriptor);
    OperationResult start(const QString &libraryPath = {});
    OperationResult step(int count = 1);
    OperationResult stop();
    void unload();
    void setPointOverlay(PointCloudData cloud);
    void setLineOverlay(QVector<WeldSeam> seams);
    void clearOverlays();

    SimulationSessionState state() const noexcept { return m_state; }
    const SimulationModelInspection &inspection() const noexcept { return m_inspection; }
    const PointCloudData &pointOverlay() const noexcept { return m_cloud; }
    const QVector<WeldSeam> &lineOverlay() const noexcept { return m_seams; }

private:
    const SimulationModelService &m_models;
    SimulationSessionState m_state = SimulationSessionState::Unloaded;
    SimulationModelDescriptor m_descriptor;
    SimulationModelInspection m_inspection;
    MujocoRuntime m_runtime;
    PointCloudData m_cloud;
    QVector<WeldSeam> m_seams;
};

} // namespace newvisi

#endif // NEWVISI_SIMULATIONSESSION_H
