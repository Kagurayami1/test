#ifndef NEWVISI_FRAMERATESAMPLER_H
#define NEWVISI_FRAMERATESAMPLER_H

#include <QObject>
#include <QString>
#include <QTimer>

namespace newvisi {

class FrameRateSampler : public QObject
{
    Q_OBJECT

public:
    explicit FrameRateSampler(QObject *parent = nullptr);

    void setActive(bool active);
    void shutdown();

    bool isActive() const noexcept { return m_active; }
    bool isShutdown() const noexcept { return m_shutdown; }
    bool isTimerActive() const noexcept { return m_timer.isActive(); }
    int framesPerSecond() const noexcept { return m_framesPerSecond; }
    QString framesPerSecondText() const;

public slots:
    void recordRenderedFrame(quint64 frameNumber = 0);
    void sampleFramesPerSecond();

signals:
    void framesPerSecondChanged(int framesPerSecond);

private:
    void setFramesPerSecond(int framesPerSecond);

    QTimer m_timer;
    int m_framesInSample = 0;
    int m_framesPerSecond = -1;
    bool m_active = false;
    bool m_shutdown = false;
};

} // namespace newvisi

#endif // NEWVISI_FRAMERATESAMPLER_H
