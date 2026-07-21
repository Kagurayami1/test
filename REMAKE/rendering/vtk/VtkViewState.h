#ifndef NEWVISI_VTKVIEWSTATE_H
#define NEWVISI_VTKVIEWSTATE_H

#include <QMetaType>
#include <QVector3D>

namespace newvisi {

enum class GeometryViewDirection {
    PositiveX,
    NegativeX,
    PositiveY,
    NegativeY,
    PositiveZ,
    NegativeZ
};

struct VtkCameraViewState
{
    QVector3D right = QVector3D(0.7071F, 0.7071F, 0.0F);
    QVector3D up = QVector3D(-0.4082F, 0.4082F, 0.8165F);
    double azimuthDegrees = -45.0;
    double elevationDegrees = 35.0;
};

} // namespace newvisi

Q_DECLARE_METATYPE(newvisi::GeometryViewDirection)
Q_DECLARE_METATYPE(newvisi::VtkCameraViewState)

#endif // NEWVISI_VTKVIEWSTATE_H
