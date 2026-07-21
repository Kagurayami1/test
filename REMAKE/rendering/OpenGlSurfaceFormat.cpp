#include "rendering/OpenGlSurfaceFormat.h"

#include <QVTKOpenGLNativeWidget.h>

namespace newvisi {

QSurfaceFormat OpenGlSurfaceFormat::applicationDefault()
{
    QSurfaceFormat format = QVTKOpenGLNativeWidget::defaultFormat();

    // MuJoCo renders through OpenGL 1.5 compatibility APIs plus the
    // ARB_framebuffer_object extension. VTK's default 3.2 core profile removes
    // that contract when applied application-wide, so keep the application
    // default compatible for SimulationViewport. GeometryViewport explicitly
    // requests QVTKOpenGLNativeWidget::defaultFormat() for its own core context.
    format.setVersion(3, 2);
    format.setProfile(QSurfaceFormat::CompatibilityProfile);
    format.setOption(QSurfaceFormat::DeprecatedFunctions);
    format.setDepthBufferSize(24);
    format.setStencilBufferSize(8);
    format.setSamples(4);
    format.setSwapInterval(1);
    return format;
}

} // namespace newvisi
