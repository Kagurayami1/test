#include "hardware/HardwareBackendFactory.h"

#include "hardware/StubBackends.h"

#include <utility>

namespace newvisi {

HardwareBackendFactory::HardwareBackendFactory()
{
    registerRobot(QStringLiteral("stub"), [] { return std::make_unique<StubRobotBackend>(); });
    registerCamera(QStringLiteral("stub"), [] { return std::make_unique<StubCameraBackend>(); });
}

void HardwareBackendFactory::registerRobot(const QString &key, RobotCreator creator)
{
    if (!key.trimmed().isEmpty() && creator) m_robots.insert(key, std::move(creator));
}

void HardwareBackendFactory::registerCamera(const QString &key, CameraCreator creator)
{
    if (!key.trimmed().isEmpty() && creator) m_cameras.insert(key, std::move(creator));
}

std::unique_ptr<IRobotBackend> HardwareBackendFactory::createRobot(const QString &key) const
{
    const auto iterator = m_robots.constFind(key);
    return iterator == m_robots.cend() ? nullptr : iterator.value()();
}

std::unique_ptr<ICameraBackend> HardwareBackendFactory::createCamera(const QString &key) const
{
    const auto iterator = m_cameras.constFind(key);
    return iterator == m_cameras.cend() ? nullptr : iterator.value()();
}

} // namespace newvisi
