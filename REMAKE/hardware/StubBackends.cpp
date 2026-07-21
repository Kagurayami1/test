#include "hardware/StubBackends.h"

#include "hardware/HardwareParameterValidator.h"

namespace newvisi {
namespace {

HardwareStatus initialStatus(const QString &key, const QString &label)
{
    HardwareStatus status;
    status.backendKey = key;
    status.label = label;
    status.detail = QStringLiteral("未接入真实 SDK");
    status.operational = false;
    status.source = {DataSourceKind::Demo, key, QStringLiteral("离线占位"), true};
    return status;
}

OperationResult notIntegrated(const QString &capability)
{
    return OperationResult::failure(ErrorCode::NotIntegrated,
                                    QStringLiteral("%1未接入真实硬件").arg(capability));
}

} // namespace

QVector<DeviceParameterSpec> StubRobotBackend::parameterSpecs() const
{
    return {{QStringLiteral("endpoint"), QStringLiteral("连接地址"), QMetaType::QString,
             QStringLiteral("offline"), {}, {}, {}, {}}};
}

OperationResult StubRobotBackend::configure(const QVariantMap &parameters)
{
    QVariantMap normalized;
    const OperationResult result = HardwareParameterValidator::validate(parameterSpecs(), parameters, normalized);
    if (!result) return result;
    m_parameters = normalized;
    return OperationResult::success();
}

OperationResult StubRobotBackend::connectDevice(const CancellationToken &token)
{
    if (token.isCancellationRequested()) return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("连接已取消"));
    m_status = initialStatus(key(), label());
    m_status.state = ConnectionState::OfflineStub;
    m_status.endpoint = m_parameters.value(QStringLiteral("endpoint"), QStringLiteral("offline")).toString();
    return OperationResult::success(QStringLiteral("已进入离线占位模式"));
}

OperationResult StubRobotBackend::disconnectDevice()
{
    m_status = initialStatus(key(), label());
    return OperationResult::success();
}

OperationResult StubRobotBackend::readTelemetry(TelemetrySnapshot &, const CancellationToken &token)
{
    if (token.isCancellationRequested()) return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("轮询已取消"));
    return notIntegrated(QStringLiteral("机器人遥测"));
}

OperationResult StubRobotBackend::readIo(IoSnapshot &, const CancellationToken &token)
{
    if (token.isCancellationRequested()) return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("轮询已取消"));
    return notIntegrated(QStringLiteral("机器人 IO"));
}

QVector<DeviceParameterSpec> StubCameraBackend::parameterSpecs() const
{
    return {{QStringLiteral("endpoint"), QStringLiteral("连接地址"), QMetaType::QString,
             QStringLiteral("offline"), {}, {}, {}, {}}};
}

OperationResult StubCameraBackend::configure(const QVariantMap &parameters)
{
    QVariantMap normalized;
    const OperationResult result = HardwareParameterValidator::validate(parameterSpecs(), parameters, normalized);
    if (!result) return result;
    m_parameters = normalized;
    return OperationResult::success();
}

OperationResult StubCameraBackend::connectDevice(const CancellationToken &token)
{
    if (token.isCancellationRequested()) return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("连接已取消"));
    m_status = initialStatus(key(), label());
    m_status.state = ConnectionState::OfflineStub;
    m_status.endpoint = m_parameters.value(QStringLiteral("endpoint"), QStringLiteral("offline")).toString();
    return OperationResult::success(QStringLiteral("已进入离线占位模式"));
}

OperationResult StubCameraBackend::disconnectDevice()
{
    m_status = initialStatus(key(), label());
    return OperationResult::success();
}

OperationResult StubCameraBackend::capturePointCloud(const QString &, const CancellationToken &token)
{
    if (token.isCancellationRequested()) return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("采集已取消"));
    return notIntegrated(QStringLiteral("相机采集"));
}

} // namespace newvisi
