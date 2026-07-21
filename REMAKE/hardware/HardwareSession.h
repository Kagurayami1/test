#ifndef NEWVISI_HARDWARESESSION_H
#define NEWVISI_HARDWARESESSION_H

#include "hardware/ICameraBackend.h"
#include "hardware/IRobotBackend.h"

#include <memory>

namespace newvisi {

class HardwareSession
{
public:
    void setRobot(std::unique_ptr<IRobotBackend> robot);
    void setCamera(std::unique_ptr<ICameraBackend> camera);
    IRobotBackend *robot() const noexcept { return m_robot.get(); }
    ICameraBackend *camera() const noexcept { return m_camera.get(); }
    OperationResult disconnectAll();

private:
    std::unique_ptr<IRobotBackend> m_robot;
    std::unique_ptr<ICameraBackend> m_camera;
};

} // namespace newvisi

#endif // NEWVISI_HARDWARESESSION_H
