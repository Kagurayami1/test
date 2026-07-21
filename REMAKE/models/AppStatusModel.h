#ifndef NEWVISI_APPSTATUSMODEL_H
#define NEWVISI_APPSTATUSMODEL_H

#include "models/HardwareTypes.h"

#include <QDateTime>
#include <QObject>

namespace newvisi {

class AppLogService;

class AppStatusModel : public QObject
{
    Q_OBJECT

public:
    enum class TelemetryMode {
        Unavailable,
        Demo,
        LiveNoData,
        Live,
        Disconnected,
    };
    Q_ENUM(TelemetryMode)

    explicit AppStatusModel(AppLogService &logService, QObject *parent = nullptr);

    QString currentTimeText() const { return m_currentTimeText; }
    QString latestStatusText() const { return m_latestStatusText; }
    QString tcpText() const { return m_tcpText; }
    QString electricText() const { return m_electricText; }
    QString currentStateText() const { return m_currentStateText; }
    QString versionText() const { return QStringLiteral("V1.0.0"); }
    QString statusTone() const;
    TelemetryMode telemetryMode() const noexcept { return m_telemetryMode; }

    void updateClock(const QDateTime &now = QDateTime::currentDateTime());
    void setTelemetryUnavailable(const QString &reason = {});
    void setDemoTelemetry(const TelemetrySnapshot &snapshot,
                          double currentAmps,
                          double voltageVolts,
                          const QString &stateText);
    void beginLiveTelemetry();
    void applyLiveTelemetry(const TelemetrySnapshot &snapshot,
                            double currentAmps,
                            double voltageVolts,
                            const QString &stateText);
    void setTelemetryDisconnected(const QString &reason = {});

signals:
    void clockChanged();
    void latestStatusChanged();
    void telemetryChanged();

private:
    void updateLatestStatus(const QString &level, const QString &message);
    void setTelemetryValues(TelemetryMode mode,
                            const TelemetrySnapshot *snapshot,
                            double currentAmps,
                            double voltageVolts,
                            const QString &stateText);
    void clearTelemetryValues(TelemetryMode mode, const QString &stateText);

    QString m_currentTimeText;
    QString m_latestStatusText;
    QString m_tcpText;
    QString m_electricText;
    QString m_currentStateText;
    TelemetryMode m_telemetryMode = TelemetryMode::Unavailable;
};

} // namespace newvisi

#endif // NEWVISI_APPSTATUSMODEL_H
