#ifndef NEWVISI_SIMULATIONOVERLAYS_H
#define NEWVISI_SIMULATIONOVERLAYS_H

#include <QFrame>
#include <QObject>
#include <QPoint>

class QLabel;
class QPushButton;
class QSlider;

namespace newvisi {

class SimulationOverlayModel;

class SimulationSpeedControl : public QWidget
{
    Q_OBJECT

public:
    SimulationSpeedControl(QString label, QString objectNamePrefix,
                           int value, QWidget *parent = nullptr);

    int value() const;
    void setValue(int value);
    bool isDragging() const noexcept { return m_dragging; }
    QPoint valueLabelPosition() const;
    int idleValueLabelX() const noexcept;
    QSlider *slider() const noexcept { return m_slider; }

signals:
    void valueEdited(int value);

protected:
    void resizeEvent(QResizeEvent *event) override;

private:
    void setDragging(bool dragging);
    void updateChildGeometry();
    void updateValueLabel();

    QLabel *m_nameLabel;
    QSlider *m_slider;
    QLabel *m_valueLabel;
    bool m_dragging = false;
};

class SystemStatusOverlay : public QFrame
{
    Q_OBJECT

public:
    explicit SystemStatusOverlay(SimulationOverlayModel &model,
                                 QWidget *parent = nullptr);

private:
    void refresh();
    static QString statusColor(const QString &value);

    SimulationOverlayModel &m_model;
    QLabel *m_valueLabels[6]{};
};

class PlaybackOverlay : public QFrame
{
    Q_OBJECT

public:
    explicit PlaybackOverlay(SimulationOverlayModel &model,
                             QWidget *parent = nullptr);

    QPushButton *toggleButton() const noexcept { return m_toggleButton; }
    SimulationSpeedControl *simulationSpeedControl() const noexcept
    {
        return m_simulationSpeedControl;
    }
    SimulationSpeedControl *stepSpeedControl() const noexcept
    {
        return m_stepSpeedControl;
    }

private:
    QPushButton *createPlaybackButton(const QString &text,
                                      const QString &objectName,
                                      const QString &toolTip);
    void refreshPlayback();
    void refreshSpeeds();
    void refreshFeedback(const QString &feedback);

    SimulationOverlayModel &m_model;
    QPushButton *m_resetButton;
    QPushButton *m_stepBackwardButton;
    QPushButton *m_toggleButton;
    QPushButton *m_stepForwardButton;
    SimulationSpeedControl *m_simulationSpeedControl;
    SimulationSpeedControl *m_stepSpeedControl;
    QLabel *m_stepAvailabilityLabel;
};

class ViewAxisOverlay : public QFrame
{
    Q_OBJECT

public:
    explicit ViewAxisOverlay(SimulationOverlayModel &model,
                             QWidget *parent = nullptr);

    double azimuth() const noexcept { return m_azimuth; }
    double elevation() const noexcept { return m_elevation; }
    QString orientationText() const;

protected:
    void paintEvent(QPaintEvent *event) override;

private:
    void setOrientation(double azimuth, double elevation);

    SimulationOverlayModel &m_model;
    double m_azimuth = 135.0;
    double m_elevation = -22.0;
};

class FrameRateOverlay : public QFrame
{
    Q_OBJECT

public:
    explicit FrameRateOverlay(SimulationOverlayModel &model,
                              QWidget *parent = nullptr);

private:
    void refresh();

    SimulationOverlayModel &m_model;
    QLabel *m_valueLabel;
};

class TcpTelemetryOverlay : public QFrame
{
    Q_OBJECT

public:
    explicit TcpTelemetryOverlay(SimulationOverlayModel &model,
                                 QWidget *parent = nullptr);

private:
    void refresh();

    SimulationOverlayModel &m_model;
    QLabel *m_tcpLabel;
    QLabel *m_electricLabel;
    QLabel *m_sourceLabel;
};

class SimulationOverlays : public QObject
{
    Q_OBJECT

public:
    SimulationOverlays(QWidget &viewportHost, SimulationOverlayModel &model,
                       QObject *parent = nullptr);

    SystemStatusOverlay *systemStatus() const noexcept { return m_systemStatus; }
    PlaybackOverlay *playback() const noexcept { return m_playback; }
    ViewAxisOverlay *viewAxis() const noexcept { return m_viewAxis; }
    FrameRateOverlay *frameRate() const noexcept { return m_frameRate; }
    TcpTelemetryOverlay *tcpTelemetry() const noexcept { return m_tcpTelemetry; }
    void syncGeometry();

protected:
    bool eventFilter(QObject *watched, QEvent *event) override;

private:
    QWidget &m_viewportHost;
    SystemStatusOverlay *m_systemStatus;
    PlaybackOverlay *m_playback;
    ViewAxisOverlay *m_viewAxis;
    FrameRateOverlay *m_frameRate;
    TcpTelemetryOverlay *m_tcpTelemetry;
};

} // namespace newvisi

#endif // NEWVISI_SIMULATIONOVERLAYS_H
