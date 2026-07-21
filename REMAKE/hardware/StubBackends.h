#ifndef NEWVISI_STUBBACKENDS_H
#define NEWVISI_STUBBACKENDS_H

#include "hardware/ICameraBackend.h"
#include "hardware/IRobotBackend.h"

namespace newvisi {

class StubRobotBackend final : public IRobotBackend
{
public:
    QString key() const override { return QStringLiteral("stub-robot"); }
    QString label() const override { return QStringLiteral("机器人离线占位后端"); }
    QVector<DeviceParameterSpec> parameterSpecs() const override;
    OperationResult configure(const QVariantMap &parameters) override;
    OperationResult connectDevice(const CancellationToken &token = {}) override;
    OperationResult disconnectDevice() override;
    HardwareStatus status() const override { return m_status; }
    OperationResult readTelemetry(TelemetrySnapshot &snapshot,
                                  const CancellationToken &token = {}) override;
    OperationResult readIo(IoSnapshot &snapshot,
                           const CancellationToken &token = {}) override;

private:
    QVariantMap m_parameters;
    HardwareStatus m_status;
};

class StubCameraBackend final : public ICameraBackend
{
public:
    QString key() const override { return QStringLiteral("stub-camera"); }
    QString label() const override { return QStringLiteral("相机离线占位后端"); }
    QVector<DeviceParameterSpec> parameterSpecs() const override;
    OperationResult configure(const QVariantMap &parameters) override;
    OperationResult connectDevice(const CancellationToken &token = {}) override;
    OperationResult disconnectDevice() override;
    HardwareStatus status() const override { return m_status; }
    OperationResult capturePointCloud(const QString &outputPath,
                                      const CancellationToken &token = {}) override;

private:
    QVariantMap m_parameters;
    HardwareStatus m_status;
};

} // namespace newvisi

#endif // NEWVISI_STUBBACKENDS_H
