#ifndef NEWVISI_VTKPOINTCLOUDLAYER_H
#define NEWVISI_VTKPOINTCLOUDLAYER_H

#include "models/GeometryData.h"

#include <memory>

class vtkRenderer;

namespace newvisi {

struct VtkPointCloudLayerDiagnostics
{
    int pointCount = 0;
    int actorCount = 0;
    bool hasColors = false;
    bool attached = false;
    double pointSize = 0.0;
    QVector3D boundsMinimum;
    QVector3D boundsMaximum;
};

class VtkPointCloudLayer
{
public:
    VtkPointCloudLayer();
    ~VtkPointCloudLayer();

    VtkPointCloudLayer(const VtkPointCloudLayer &) = delete;
    VtkPointCloudLayer &operator=(const VtkPointCloudLayer &) = delete;

    bool setData(const PointCloudData &cloud);
    void clear();
    void attach(vtkRenderer *renderer);
    void detach();

    VtkPointCloudLayerDiagnostics diagnostics() const noexcept;

private:
    class Private;
    std::unique_ptr<Private> d;
};

} // namespace newvisi

#endif // NEWVISI_VTKPOINTCLOUDLAYER_H
