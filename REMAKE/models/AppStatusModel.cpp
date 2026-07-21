#include "models/AppStatusModel.h"

#include "services/AppLogService.h"

#include <QTimer>

namespace newvisi {
namespace {

QString levelName(LogLevel level)
{
    switch (level) {
    case LogLevel::Debug: return QStringLiteral("DEBUG");
    case LogLevel::Info: return QStringLiteral("INFO");
    case LogLevel::Warning: return QStringLiteral("WARN");
    case LogLevel::Error: return QStringLiteral("ERROR");
    }
    return QStringLiteral("INFO");
}

QString emptyTcpText()
{
    return QStringLiteral("TCP X: -- Y: -- Z: -- Rx: -- Ry: -- Rz: --");
}

QString emptyElectricText()
{
    return QStringLiteral("电流: -- A | 电压: -- V");
}

} // namespace

AppStatusModel::AppStatusModel(AppLogService &logService, QObject *parent)
    : QObject(parent)
{
    updateClock();
    setTelemetryUnavailable();

    const QVector<AppLogEntry> existingEntries = logService.entries();
    if (existingEntries.isEmpty()) {
        updateLatestStatus(QStringLiteral("INFO"), {});
    } else {
        const AppLogEntry &entry = existingEntries.constLast();
        updateLatestStatus(levelName(entry.level), entry.message);
    }

    connect(&logService, &AppLogService::entryAdded, this,
            [this](const QString &level, const QString &, const QString &message,
                   const QDateTime &) {
                updateLatestStatus(level, message);
            });

    auto *clockTimer = new QTimer(this);
    clockTimer->setInterval(1000);
    connect(clockTimer, &QTimer::timeout, this, [this] { updateClock(); });
    clockTimer->start();
}

QString AppStatusModel::statusTone() const
{
    switch (m_telemetryMode) {
    case TelemetryMode::Live: return QStringLiteral("ok");
    case TelemetryMode::Disconnected: return QStringLiteral("error");
    case TelemetryMode::Unavailable:
    case TelemetryMode::Demo:
    case TelemetryMode::LiveNoData:
        return QStringLiteral("warning");
    }
    return QStringLiteral("warning");
}

void AppStatusModel::updateClock(const QDateTime &now)
{
    const QString formatted = now.toString(QStringLiteral("yyyy-MM-dd HH:mm:ss"));
    if (formatted == m_currentTimeText) {
        return;
    }
    m_currentTimeText = formatted;
    emit clockChanged();
}

void AppStatusModel::setTelemetryUnavailable(const QString &reason)
{
    clearTelemetryValues(
        TelemetryMode::Unavailable,
        reason.trimmed().isEmpty() ? QStringLiteral("遥测后端未接入") : reason.trimmed());
}

void AppStatusModel::setDemoTelemetry(const TelemetrySnapshot &snapshot,
                                      double currentAmps,
                                      double voltageVolts,
                                      const QString &stateText)
{
    setTelemetryValues(TelemetryMode::Demo, &snapshot, currentAmps, voltageVolts,
                       stateText.trimmed().isEmpty() ? QStringLiteral("仿真就绪")
                                                     : stateText.trimmed());
}

void AppStatusModel::beginLiveTelemetry()
{
    clearTelemetryValues(TelemetryMode::LiveNoData, QStringLiteral("暂无数据"));
}

void AppStatusModel::applyLiveTelemetry(const TelemetrySnapshot &snapshot,
                                        double currentAmps,
                                        double voltageVolts,
                                        const QString &stateText)
{
    setTelemetryValues(TelemetryMode::Live, &snapshot, currentAmps, voltageVolts,
                       stateText.trimmed().isEmpty() ? QStringLiteral("已连接")
                                                     : stateText.trimmed());
}

void AppStatusModel::setTelemetryDisconnected(const QString &reason)
{
    clearTelemetryValues(
        TelemetryMode::Disconnected,
        reason.trimmed().isEmpty() ? QStringLiteral("遥测连接已断开") : reason.trimmed());
}

void AppStatusModel::updateLatestStatus(const QString &level, const QString &message)
{
    const QString normalized = level.trimmed().toUpper();
    QString next;
    if (normalized == QStringLiteral("ERROR")) {
        next = QStringLiteral("ERROR: %1").arg(message);
    } else if (normalized == QStringLiteral("WARN")
               || normalized == QStringLiteral("WARNING")) {
        next = QStringLiteral("WARN: %1").arg(message);
    } else {
        next = QStringLiteral("日志就绪");
    }
    if (next == m_latestStatusText) {
        return;
    }
    m_latestStatusText = next;
    emit latestStatusChanged();
}

void AppStatusModel::setTelemetryValues(TelemetryMode mode,
                                        const TelemetrySnapshot *snapshot,
                                        double currentAmps,
                                        double voltageVolts,
                                        const QString &stateText)
{
    if (!snapshot) {
        clearTelemetryValues(mode, stateText);
        return;
    }

    const Pose6 &tcp = snapshot->tcp;
    m_tcpText = QStringLiteral("TCP X: %1 Y: %2 Z: %3 Rx: %4 Ry: %5 Rz: %6")
                    .arg(tcp.x, 0, 'f', 3)
                    .arg(tcp.y, 0, 'f', 3)
                    .arg(tcp.z, 0, 'f', 3)
                    .arg(tcp.rx, 0, 'f', 2)
                    .arg(tcp.ry, 0, 'f', 2)
                    .arg(tcp.rz, 0, 'f', 2);
    m_electricText = QStringLiteral("电流: %1 A | 电压: %2 V")
                         .arg(qMax(0.0, currentAmps), 0, 'f', 0)
                         .arg(qMax(0.0, voltageVolts), 0, 'f', 1);
    m_telemetryMode = mode;
    const QString sourceText = mode == TelemetryMode::Demo
        ? QStringLiteral("演示") : QStringLiteral("实时");
    m_currentStateText = QStringLiteral("当前状态: %1 · %2").arg(sourceText, stateText);
    emit telemetryChanged();
}

void AppStatusModel::clearTelemetryValues(TelemetryMode mode, const QString &stateText)
{
    m_telemetryMode = mode;
    m_tcpText = emptyTcpText();
    m_electricText = emptyElectricText();

    QString sourceText;
    switch (mode) {
    case TelemetryMode::Unavailable: sourceText = QStringLiteral("未接入"); break;
    case TelemetryMode::LiveNoData: sourceText = QStringLiteral("实时"); break;
    case TelemetryMode::Disconnected: sourceText = QStringLiteral("断连"); break;
    case TelemetryMode::Demo: sourceText = QStringLiteral("演示"); break;
    case TelemetryMode::Live: sourceText = QStringLiteral("实时"); break;
    }
    m_currentStateText = QStringLiteral("当前状态: %1 · %2").arg(sourceText, stateText);
    emit telemetryChanged();
}

} // namespace newvisi
