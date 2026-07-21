#include "pages/workpiece_preview/WorkpieceViewportPresenter.h"

#include "pages/workpiece_preview/rendering/GeometryViewport.h"

#include <QEvent>

namespace newvisi {

WorkpieceViewportPresenter::WorkpieceViewportPresenter(
    GeometryViewport &viewport, QObject *parent)
    : QObject(parent)
    , m_viewport(&viewport)
    , m_overlay(new WorkpieceViewportOverlay(&viewport))
    , m_placeholder(new QLabel(QStringLiteral("请选择 STL 或 PCD 工件"),
                               &viewport))
    , m_frameRateSampler(new FrameRateSampler(this))
{
    m_placeholder->setObjectName(QStringLiteral("geometryViewportPlaceholder"));
    m_placeholder->setAlignment(Qt::AlignCenter);
    m_placeholder->setAttribute(Qt::WA_TransparentForMouseEvents);
    m_placeholder->setStyleSheet(QStringLiteral(
        "QLabel { color: #7890a3; background: transparent; "
        "font-size: 14px; font-weight: 600; padding: 24px; }"));

    connect(&viewport, &GeometryViewport::sceneChanged,
            this, [this](GeometryViewport::SceneKind, quint64) {
        syncPlaceholder();
        syncActivity();
    });
    connect(&viewport, &GeometryViewport::cameraViewStateChanged,
            m_overlay, &WorkpieceViewportOverlay::setCameraViewState);
    connect(&viewport, &VtkViewportBase::frameRendered,
            m_frameRateSampler, &FrameRateSampler::recordRenderedFrame);
    connect(&viewport, &VtkViewportBase::renderingEnabledChanged,
            this, [this](bool) { syncActivity(); });
    connect(m_frameRateSampler, &FrameRateSampler::framesPerSecondChanged,
            m_overlay, &WorkpieceViewportOverlay::setFramesPerSecond);
    connect(m_overlay, &WorkpieceViewportOverlay::viewDirectionRequested,
            &viewport, &GeometryViewport::setPresetView);

    viewport.installEventFilter(this);
    m_overlay->setCameraViewState(viewport.cameraViewState());
    syncGeometry();
    syncPlaceholder();
    syncActivity();
}

WorkpieceViewportPresenter::~WorkpieceViewportPresenter()
{
    shutdown();
}

void WorkpieceViewportPresenter::setActive(bool active)
{
    if (m_shutdown || m_pageActive == active) return;
    m_pageActive = active;
    syncActivity();
}

void WorkpieceViewportPresenter::shutdown()
{
    if (m_shutdown) return;
    m_pageActive = false;
    syncActivity();
    m_shutdown = true;

    if (m_viewport) {
        m_viewport->removeEventFilter(this);
        disconnect(m_viewport.data(), nullptr, this, nullptr);
        if (m_overlay) {
            disconnect(m_viewport.data(), nullptr, m_overlay.data(), nullptr);
            disconnect(m_overlay.data(), nullptr, m_viewport.data(), nullptr);
        }
        if (m_frameRateSampler) {
            disconnect(m_viewport.data(), nullptr, m_frameRateSampler, nullptr);
        }
    }
    if (m_frameRateSampler) {
        if (m_overlay) {
            disconnect(m_frameRateSampler, nullptr, m_overlay.data(), nullptr);
        }
        m_frameRateSampler->shutdown();
    }
    if (m_overlay) {
        m_overlay->setViewportActive(false);
        m_overlay->hide();
    }
    if (m_placeholder) m_placeholder->hide();
}

bool WorkpieceViewportPresenter::eventFilter(QObject *watched, QEvent *event)
{
    if (watched == m_viewport) {
        switch (event->type()) {
        case QEvent::Resize:
            syncGeometry();
            break;
        case QEvent::Show:
        case QEvent::Hide:
            syncActivity();
            break;
        default:
            break;
        }
    }
    return QObject::eventFilter(watched, event);
}

void WorkpieceViewportPresenter::syncGeometry()
{
    if (m_shutdown || !m_viewport) return;
    if (m_placeholder) {
        m_placeholder->setGeometry(m_viewport->rect());
        m_placeholder->raise();
    }
    if (m_overlay) m_overlay->syncGeometry(m_viewport->rect());
}

void WorkpieceViewportPresenter::syncActivity()
{
    if (!m_viewport || !m_overlay || !m_frameRateSampler) return;
    const bool viewportActive = !m_shutdown && m_pageActive
                                && m_viewport->isVisible()
                                && m_viewport->isRenderingEnabled();
    const bool sceneAvailable = m_viewport->sceneKind()
                                != GeometryViewport::SceneKind::None;
    m_frameRateSampler->setActive(viewportActive && sceneAvailable);
    m_overlay->setSceneAvailable(sceneAvailable);
    m_overlay->setViewportActive(viewportActive);
}

void WorkpieceViewportPresenter::syncPlaceholder()
{
    if (!m_placeholder || !m_viewport) return;
    const bool sceneAvailable = m_viewport->sceneKind()
                                != GeometryViewport::SceneKind::None;
    m_placeholder->setVisible(!m_shutdown && !sceneAvailable);
    if (!sceneAvailable) m_placeholder->raise();
    if (m_overlay) m_overlay->raise();
}

} // namespace newvisi
