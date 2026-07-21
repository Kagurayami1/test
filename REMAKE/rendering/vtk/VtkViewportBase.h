#ifndef NEWVISI_VTKVIEWPORTBASE_H
#define NEWVISI_VTKVIEWPORTBASE_H

#include <QVTKOpenGLNativeWidget.h>

#include <memory>

class QHideEvent;
class QShowEvent;
class vtkGenericOpenGLRenderWindow;
class vtkRenderer;

namespace newvisi {

class VtkViewportBasePrivate;

class VtkViewportBase : public QVTKOpenGLNativeWidget
{
    Q_OBJECT

public:
    explicit VtkViewportBase(QWidget *parent = nullptr);
    ~VtkViewportBase() override;

    void requestRender();
    void setRenderingEnabled(bool enabled);
    virtual void shutdown();

    bool isShutdown() const noexcept { return m_shutdown; }
    bool isRenderingEnabled() const noexcept { return m_renderingEnabled; }
    bool usesVtkRenderWindow() const noexcept;
    quint64 renderedFrameCount() const noexcept { return m_renderedFrameCount; }
    quint64 contextGeneration() const noexcept { return m_contextGeneration; }
    quintptr renderSurfaceIdentity() const noexcept;
    quintptr renderWindowIdentity() const noexcept;

signals:
    void frameRendered(quint64 frameNumber);
    void renderingEnabledChanged(bool enabled);
    void openGlContextCreated(quint64 generation);
    void openGlContextReleased(quint64 generation);

protected:
    vtkRenderer *vtkRendererInstance() const noexcept;
    vtkGenericOpenGLRenderWindow *vtkRenderWindowInstance() const noexcept;
    bool hasActiveOpenGlContext() const noexcept { return m_contextActive; }

    void initializeGL() override;
    void paintGL() override;
    void showEvent(QShowEvent *event) override;
    void hideEvent(QHideEvent *event) override;

private slots:
    void cleanupOpenGlContext();
    void renderNow();

private:
    std::unique_ptr<VtkViewportBasePrivate> m_vtk;
    bool m_renderingEnabled = true;
    bool m_renderWhenVisible = false;
    bool m_contextActive = false;
    bool m_shutdown = false;
    quint64 m_renderedFrameCount = 0;
    quint64 m_contextGeneration = 0;
};

} // namespace newvisi

#endif // NEWVISI_VTKVIEWPORTBASE_H
