#ifndef NEWVISI_OPENGLSURFACEFORMAT_H
#define NEWVISI_OPENGLSURFACEFORMAT_H

#include <QSurfaceFormat>

namespace newvisi {

class OpenGlSurfaceFormat final
{
public:
    static QSurfaceFormat applicationDefault();

private:
    OpenGlSurfaceFormat() = delete;
};

} // namespace newvisi

#endif // NEWVISI_OPENGLSURFACEFORMAT_H
