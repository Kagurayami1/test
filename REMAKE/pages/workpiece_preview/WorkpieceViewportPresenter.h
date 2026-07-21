#ifndef NEWVISI_WORKPIECEVIEWPORTPRESENTER_H
#define NEWVISI_WORKPIECEVIEWPORTPRESENTER_H

#include "pages/workpiece_preview/FrameRateSampler.h"
#include "pages/workpiece_preview/WorkpieceViewportOverlay.h"

#include <QLabel>
#include <QObject>
#include <QPointer>

namespace newvisi {

class GeometryViewport;

class WorkpieceViewportPresenter : public QObject
{
    Q_OBJECT

public:
    explicit WorkpieceViewportPresenter(GeometryViewport &viewport,
                                        QObject *parent = nullptr);
    ~WorkpieceViewportPresenter() override;

    void setActive(bool active);
    void shutdown();

    bool isActive() const noexcept { return m_pageActive; }
    bool isShutdown() const noexcept { return m_shutdown; }
    WorkpieceViewportOverlay *overlay() const noexcept { return m_overlay.data(); }
    FrameRateSampler *frameRateSampler() const noexcept { return m_frameRateSampler; }
    QLabel *placeholderLabel() const noexcept { return m_placeholder.data(); }

protected:
    bool eventFilter(QObject *watched, QEvent *event) override;

private:
    void syncGeometry();
    void syncActivity();
    void syncPlaceholder();

    QPointer<GeometryViewport> m_viewport;
    QPointer<WorkpieceViewportOverlay> m_overlay;
    QPointer<QLabel> m_placeholder;
    FrameRateSampler *m_frameRateSampler = nullptr;
    bool m_pageActive = true;
    bool m_shutdown = false;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEVIEWPORTPRESENTER_H
