#include "hardware/HardwareSession.h"

#include "hardware/HardwareCallGuard.h"

#include <utility>

namespace newvisi {

void HardwareSession::setRobot(std::unique_ptr<IRobotBackend> robot)
{
    if (m_robot) HardwareCallGuard::invoke(QStringLiteral("断开机器人"), [this] { return m_robot->disconnectDevice(); });
    m_robot = std::move(robot);
}

void HardwareSession::setCamera(std::unique_ptr<ICameraBackend> camera)
{
    if (m_camera) HardwareCallGuard::invoke(QStringLiteral("断开相机"), [this] { return m_camera->disconnectDevice(); });
    m_camera = std::move(camera);
}

OperationResult HardwareSession::disconnectAll()
{
    OperationResult result = OperationResult::success();
    if (m_camera) {
        const OperationResult cameraResult = HardwareCallGuard::invoke(
            QStringLiteral("断开相机"), [this] { return m_camera->disconnectDevice(); });
        if (!cameraResult) result = cameraResult;
    }
    if (m_robot) {
        const OperationResult robotResult = HardwareCallGuard::invoke(
            QStringLiteral("断开机器人"), [this] { return m_robot->disconnectDevice(); });
        if (!robotResult && result) result = robotResult;
    }
    return result;
}

} // namespace newvisi
