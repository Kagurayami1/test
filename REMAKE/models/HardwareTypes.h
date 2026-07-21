#ifndef NEWVISI_HARDWARETYPES_H
#define NEWVISI_HARDWARETYPES_H

#include "models/DataSource.h"

#include <QDateTime>
#include <QString>
#include <QVariant>
#include <QVariantMap>
#include <QVector>
#include <array>
#include <optional>

namespace newvisi {

struct Pose6
{
    double x = 0.0;
    double y = 0.0;
    double z = 0.0;
    double rx = 0.0;
    double ry = 0.0;
    double rz = 0.0;
};

enum class ConnectionState { Disconnected, Connecting, Connected, OfflineStub, Error };

struct DeviceParameterSpec
{
    QString key;
    QString label;
    QMetaType::Type type = QMetaType::QString;
    QVariant defaultValue;
    std::optional<double> minimum;
    std::optional<double> maximum;
    QString unit;
    QVariantList choices;
};

struct HardwareStatus
{
    ConnectionState state = ConnectionState::Disconnected;
    QString backendKey;
    QString label;
    QString endpoint;
    QString detail;
    bool operational = false;
    DataSourceInfo source;
};

struct TelemetrySnapshot
{
    QDateTime timestamp;
    Pose6 tcp;
    QVector<double> jointsRadians;
    QVariantMap fields;
};

struct IoSnapshot
{
    QDateTime timestamp;
    QVector<bool> digitalInputs;
    QVector<bool> digitalOutputs;
    QVariantMap analogValues;
};

struct AlarmEvent
{
    QDateTime timestamp;
    QString code;
    QString message;
    QString severity;
    bool active = true;
};

} // namespace newvisi

#endif // NEWVISI_HARDWARETYPES_H
