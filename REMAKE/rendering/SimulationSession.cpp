#include "rendering/SimulationSession.h"

#include <utility>

namespace newvisi {

SimulationSession::SimulationSession(const SimulationModelService &models)
    : m_models(models)
{
}

OperationResult SimulationSession::load(const SimulationModelDescriptor &descriptor)
{
    m_runtime.closeModel();
    m_descriptor = descriptor;
    const OperationResult result = m_models.inspectModel(descriptor, m_inspection);
    m_state = result ? SimulationSessionState::OfflineReady : SimulationSessionState::Error;
    return result;
}

OperationResult SimulationSession::start(const QString &libraryPath)
{
    if (m_state != SimulationSessionState::OfflineReady && m_state != SimulationSessionState::Stopped) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("仿真模型尚未离线校验"));
    }
    const OperationResult result = m_runtime.openModel(m_descriptor.xmlPath, libraryPath);
    if (result) m_state = SimulationSessionState::Running;
    return result;
}

OperationResult SimulationSession::step(int count)
{
    if (m_state != SimulationSessionState::Running) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("仿真会话未运行"));
    }
    return m_runtime.step(count);
}

OperationResult SimulationSession::stop()
{
    if (m_state == SimulationSessionState::Unloaded) {
        return OperationResult::failure(ErrorCode::InvalidArgument, QStringLiteral("仿真会话未加载"));
    }
    m_runtime.closeModel();
    m_state = SimulationSessionState::Stopped;
    return OperationResult::success();
}

void SimulationSession::unload()
{
    m_runtime.closeModel();
    clearOverlays();
    m_descriptor = {};
    m_inspection = {};
    m_state = SimulationSessionState::Unloaded;
}

void SimulationSession::setPointOverlay(PointCloudData cloud) { m_cloud = std::move(cloud); }
void SimulationSession::setLineOverlay(QVector<WeldSeam> seams) { m_seams = std::move(seams); }
void SimulationSession::clearOverlays() { m_cloud = {}; m_seams.clear(); }

} // namespace newvisi
