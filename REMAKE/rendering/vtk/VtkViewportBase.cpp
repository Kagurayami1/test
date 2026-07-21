#include "rendering/vtk/VtkViewportBase.h"

#include "rendering/vtk/VtkRenderScheduler.h"

#include <QHideEvent>
#include <QMetaObject>
#include <QOpenGLContext>
#include <QShowEvent>
#include <QSurfaceFormat>
#include <QThread>

#include <vtkGenericOpenGLRenderWindow.h>
#include <vtkRenderer.h>
#include <vtkSmartPointer.h>

namespace newvisi {

class VtkViewportBasePrivate
{
public:
    vtkSmartPointer<vtkGenericOpenGLRenderWindow> renderWindow;
    vtkSmartPointer<vtkRenderer> renderer;
    VtkRenderScheduler scheduler;
};

VtkViewportBase::VtkViewportBase(QWidget *parent)
    : QVTKOpenGLNativeWidget(parent)
    , m_vtk(std::make_unique<VtkViewportBasePrivate>())
{
    QSurfaceFormat requested = QVTKOpenGLNativeWidget::defaultFormat();
    requested.setDepthBufferSize(24);
    requested.setStencilBufferSize(8);
    requested.setSamples(4);
    setFormat(requested);
    setUpdateBehavior(QOpenGLWidget::NoPartialUpdate);

    m_vtk->renderWindow = vtkSmartPointer<vtkGenericOpenGLRenderWindow>::New();
    m_vtk->renderWindow->SetMultiSamples(4);
    setRenderWindow(m_vtk->renderWindow);

    m_vtk->renderer = vtkSmartPointer<vtkRenderer>::New();
    m_vtk->renderWindow->AddRenderer(m_vtk->renderer);

    connect(&m_vtk->scheduler, &VtkRenderScheduler::renderDue,
            this, &VtkViewportBase::renderNow);
}

VtkViewportBase::~VtkViewportBase()
{
    shutdown();
}

void VtkViewportBase::requestRender()
{
    m_vtk->scheduler.requestRender();
}

void VtkViewportBase::setRenderingEnabled(bool enabled)
{
    if (m_shutdown || m_renderingEnabled == enabled) return;
    m_renderingEnabled = enabled;
    emit renderingEnabledChanged(enabled);
    if (enabled) requestRender();
}

void VtkViewportBase::shutdown()
{
    if (thread() != QThread::currentThread()) {
        QMetaObject::invokeMethod(this, &VtkViewportBase::shutdown,
                                  Qt::BlockingQueuedConnection);
        return;
    }
    if (m_shutdown) return;

    m_shutdown = true;
    m_renderingEnabled = false;
    m_renderWhenVisible = false;
    m_vtk->scheduler.stop();
    if (context()) {
        disconnect(context(), &QOpenGLContext::aboutToBeDestroyed,
                   this, &VtkViewportBase::cleanupOpenGlContext);
    }
    if (renderWindow()) {
        setRenderWindow(static_cast<vtkGenericOpenGLRenderWindow *>(nullptr));
    }
    emit renderingEnabledChanged(false);
}

bool VtkViewportBase::usesVtkRenderWindow() const noexcept
{
    return m_vtk && m_vtk->renderWindow
        && renderWindow() == m_vtk->renderWindow.Get();
}

quintptr VtkViewportBase::renderSurfaceIdentity() const noexcept
{
    return reinterpret_cast<quintptr>(this);
}

quintptr VtkViewportBase::renderWindowIdentity() const noexcept
{
    return m_vtk
        ? reinterpret_cast<quintptr>(m_vtk->renderWindow.Get()) : 0;
}

vtkRenderer *VtkViewportBase::vtkRendererInstance() const noexcept
{
    return m_vtk ? m_vtk->renderer.Get() : nullptr;
}

vtkGenericOpenGLRenderWindow *VtkViewportBase::vtkRenderWindowInstance() const noexcept
{
    return m_vtk ? m_vtk->renderWindow.Get() : nullptr;
}

void VtkViewportBase::initializeGL()
{
    QVTKOpenGLNativeWidget::initializeGL();
    ++m_contextGeneration;
    m_contextActive = true;
    if (context()) {
        connect(context(), &QOpenGLContext::aboutToBeDestroyed,
                this, &VtkViewportBase::cleanupOpenGlContext,
                Qt::ConnectionType(Qt::DirectConnection | Qt::UniqueConnection));
    }
    emit openGlContextCreated(m_contextGeneration);
}

void VtkViewportBase::paintGL()
{
    QVTKOpenGLNativeWidget::paintGL();
}

void VtkViewportBase::showEvent(QShowEvent *event)
{
    QVTKOpenGLNativeWidget::showEvent(event);
    if (m_renderWhenVisible) {
        m_renderWhenVisible = false;
        requestRender();
    }
}

void VtkViewportBase::hideEvent(QHideEvent *event)
{
    m_renderWhenVisible = true;
    QVTKOpenGLNativeWidget::hideEvent(event);
}

void VtkViewportBase::cleanupOpenGlContext()
{
    if (!m_contextActive) return;
    m_contextActive = false;
    emit openGlContextReleased(m_contextGeneration);
}

void VtkViewportBase::renderNow()
{
    if (m_shutdown || !m_renderingEnabled || !m_vtk->renderWindow) return;
    if (!isVisible()) {
        m_renderWhenVisible = true;
        return;
    }

    m_renderWhenVisible = false;
    m_vtk->renderWindow->Render();
    ++m_renderedFrameCount;
    emit frameRendered(m_renderedFrameCount);
}

} // namespace newvisi
