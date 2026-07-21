#ifndef NEWVISI_HARDWAREBACKENDFACTORY_H
#define NEWVISI_HARDWAREBACKENDFACTORY_H

#include "hardware/ICameraBackend.h"
#include "hardware/IRobotBackend.h"

#include <QHash>
#include <functional>
#include <memory>

namespace newvisi {

class HardwareBackendFactory
{
public:
    using RobotCreator = std::function<std::unique_ptr<IRobotBackend>()>;
    using CameraCreator = std::function<std::unique_ptr<ICameraBackend>()>;

    HardwareBackendFactory();
    void registerRobot(const QString &key, RobotCreator creator);
    void registerCamera(const QString &key, CameraCreator creator);
    QStringList robotKeys() const { return m_robots.keys(); }
    QStringList cameraKeys() const { return m_cameras.keys(); }
    std::unique_ptr<IRobotBackend> createRobot(const QString &key) const;
    std::unique_ptr<ICameraBackend> createCamera(const QString &key) const;

private:
    QHash<QString, RobotCreator> m_robots;
    QHash<QString, CameraCreator> m_cameras;
};

} // namespace newvisi

#endif // NEWVISI_HARDWAREBACKENDFACTORY_H
