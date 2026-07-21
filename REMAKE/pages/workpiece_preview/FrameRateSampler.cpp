#include "pages/workpiece_preview/FrameRateSampler.h"

namespace newvisi {

FrameRateSampler::FrameRateSampler(QObject *parent)
    : QObject(parent)
{
    m_timer.setInterval(1000);
    m_timer.setTimerType(Qt::CoarseTimer);
    connect(&m_timer, &QTimer::timeout,
            this, &FrameRateSampler::sampleFramesPerSecond);
}

void FrameRateSampler::setActive(bool active)
{
    if (m_shutdown || m_active == active) return;
    m_active = active;
    m_framesInSample = 0;
    setFramesPerSecond(-1);
    if (active) m_timer.start();
    else m_timer.stop();
}

void FrameRateSampler::shutdown()
{
    if (m_shutdown) return;
    setActive(false);
    m_shutdown = true;
}

QString FrameRateSampler::framesPerSecondText() const
{
    return m_framesPerSecond < 0
        ? QStringLiteral("FPS: --")
        : QStringLiteral("FPS: %1").arg(m_framesPerSecond);
}

void FrameRateSampler::recordRenderedFrame(quint64 frameNumber)
{
    Q_UNUSED(frameNumber)
    if (!m_active || m_shutdown) return;
    ++m_framesInSample;
}

void FrameRateSampler::sampleFramesPerSecond()
{
    if (!m_active || m_shutdown) {
        m_framesInSample = 0;
        setFramesPerSecond(-1);
        return;
    }
    const int sampledFrames = m_framesInSample;
    m_framesInSample = 0;
    setFramesPerSecond(sampledFrames > 0 ? sampledFrames : -1);
}

void FrameRateSampler::setFramesPerSecond(int framesPerSecond)
{
    if (m_framesPerSecond == framesPerSecond) return;
    m_framesPerSecond = framesPerSecond;
    emit framesPerSecondChanged(framesPerSecond);
}

} // namespace newvisi
