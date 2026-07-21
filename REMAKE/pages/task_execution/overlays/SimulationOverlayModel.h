#ifndef NEWVISI_SIMULATIONOVERLAYMODEL_H
#define NEWVISI_SIMULATIONOVERLAYMODEL_H

#include <QObject>
#include <QString>
#include <QTimer>

namespace newvisi {

class AppStatusModel;
class SimulationController;

class SimulationOverlayModel : public QObject
{
    Q_OBJECT

public:
    explicit SimulationOverlayModel(SimulationController &controller,
                                    AppStatusModel *appStatusModel = nullptr,
                                    QObject *parent = nullptr);

    QString robotStatus() const { return m_robotStatus; }
    QString welderStatus() const { return QStringLiteral("未接入"); }
    QString globalCameraStatus() const { return QStringLiteral("未连接"); }
    QString localCameraStatus() const { return QStringLiteral("未接入"); }
    QString torchCleanerStatus() const { return QStringLiteral("未接入"); }
    QString gasPressureStatus() const { return QStringLiteral("关闭"); }

    QString tcpText() const { return m_tcpText; }
    QString electricText() const { return m_electricText; }
    QString telemetrySourceText() const { return m_telemetrySourceText; }
    QString telemetryTone() const { return m_telemetryTone; }

    bool playbackRunning() const noexcept { return m_playbackRunning; }
    int simulationSpeed() const noexcept { return m_simulationSpeed; }
    int stepSpeed() const noexcept { return m_stepSpeed; }
    QString actionFeedback() const { return m_actionFeedback; }

    double cameraAzimuth() const noexcept { return m_cameraAzimuth; }
    double cameraElevation() const noexcept { return m_cameraElevation; }
    int framesPerSecond() const noexcept { return m_framesPerSecond; }
    QString framesPerSecondText() const;

    void setViewportActive(bool active);

public slots:
    void resetSimulation();
    void togglePlayback();
    void requestStepBackward();
    void requestStepForward();
    void setSimulationSpeed(int value);
    void setStepSpeed(int value);

signals:
    void systemStatusChanged();
    void telemetryChanged();
    void playbackChanged();
    void speedChanged();
    void actionFeedbackChanged(QString feedback);
    void cameraChanged(double azimuthDegrees, double elevationDegrees);
    void framesPerSecondChanged();
    void logMessage(QString message, QString level);

private slots:
    void sampleFramesPerSecond();

private:
    void syncSimulationState();
    void syncTelemetry();
    void setActionFeedback(const QString &feedback);
    void publishFailure(const QString &action, const QString &message);
    void requestUnavailableStep(const QString &action);

    SimulationController &m_controller;
    AppStatusModel *m_appStatusModel = nullptr;
    QString m_robotStatus = QStringLiteral("未接入");
    QString m_tcpText = QStringLiteral("TCP X: -- Y: -- Z: -- Rx: -- Ry: -- Rz: --");
    QString m_electricText = QStringLiteral("电流: -- A | 电压: -- V");
    QString m_telemetrySourceText = QStringLiteral("未接入");
    QString m_telemetryTone = QStringLiteral("warning");
    QString m_actionFeedback;
    bool m_playbackRunning = false;
    int m_simulationSpeed = 9;
    int m_stepSpeed = 10;
    double m_cameraAzimuth = 135.0;
    double m_cameraElevation = -22.0;
    QTimer m_frameRateTimer;
    int m_framesInCurrentSample = 0;
    int m_framesPerSecond = -1;
    bool m_viewportActive = false;
    bool m_hasRenderedFrameSinceActivation = false;
};

} // namespace newvisi

#endif // NEWVISI_SIMULATIONOVERLAYMODEL_H
