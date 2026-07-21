#ifndef NEWVISI_SIMULATIONVIEWPORT_H
#define NEWVISI_SIMULATIONVIEWPORT_H

#include "rendering/MuJoCoScene.h"
#include "rendering/SimulationModelService.h"

#include <QOpenGLWidget>
#include <QPoint>
#include <memory>

namespace newvisi {

class SimulationViewport : public QOpenGLWidget
{
    Q_OBJECT

public:
    static constexpr int DefaultMsaaSampleCount = 4;

    explicit SimulationViewport(QWidget *parent = nullptr);
    ~SimulationViewport() override;

    static int configuredMsaaSampleCount();

    OperationResult adoptScene(std::unique_ptr<MuJoCoScene> scene,
                               const SimulationModelDescriptor &descriptor);
    void showOfflineModel(const SimulationModelDescriptor &descriptor,
                          const SimulationModelInspection &inspection,
                          const QString &message);
    void showMessage(const QString &message);
    void clearScene();
    void shutdown();

    void setRenderingEnabled(bool enabled);
    bool isRenderingEnabled() const noexcept { return m_renderingEnabled; }
    bool hasScene() const noexcept { return m_scene && m_scene->isSceneReady(); }
    MuJoCoScene *scene() const noexcept { return m_scene.get(); }
    QString currentModelKey() const { return m_descriptor.key; }
    QString message() const { return m_message; }
    quint64 renderedFrameCount() const noexcept { return m_renderedFrameCount; }
    quint64 contextGeneration() const noexcept { return m_contextGeneration; }
    int requestedMsaaSampleCount() const noexcept { return m_requestedMsaaSampleCount; }
    int actualMsaaSampleCount() const noexcept { return m_actualMsaaSampleCount; }

    void setCameraOrientation(double azimuthDegrees, double elevationDegrees);
    MuJoCoScene::CameraState cameraState() const noexcept;

signals:
    void cameraOrientationChanged(double azimuthDegrees, double elevationDegrees);
    void renderingError(QString message);
    void frameRendered(quint64 frameNumber);
    void openGlContextCreated(quint64 generation);
    void openGlContextReleased(quint64 generation);
    void multisamplingConfigured(int requestedSamples, int actualSamples);

protected:
    void initializeGL() override;
    void paintGL() override;
    void mousePressEvent(QMouseEvent *event) override;
    void mouseReleaseEvent(QMouseEvent *event) override;
    void mouseMoveEvent(QMouseEvent *event) override;
    void wheelEvent(QWheelEvent *event) override;

private slots:
    void cleanupOpenGlContext();

private:
    enum class DragMode { None, Rotate, Pan, Zoom };

    void releaseSceneRenderer();
    void drawFallback();
    void publishCameraIfChanged();
    void updateActualMsaaSampleCount();

    int m_requestedMsaaSampleCount = DefaultMsaaSampleCount;
    int m_actualMsaaSampleCount = -1;
    std::unique_ptr<MuJoCoScene> m_scene;
    SimulationModelDescriptor m_descriptor;
    SimulationModelInspection m_offlineInspection;
    QString m_message = QStringLiteral("3D机器人焊接仿真视图");
    bool m_renderingEnabled = true;
    bool m_contextCleanupInProgress = false;
    bool m_shutdown = false;
    DragMode m_dragMode = DragMode::None;
    QPoint m_lastMousePosition;
    MuJoCoScene::CameraState m_lastPublishedCamera;
    quint64 m_renderedFrameCount = 0;
    quint64 m_contextGeneration = 0;
    QString m_lastRenderingError;
};

} // namespace newvisi

#endif // NEWVISI_SIMULATIONVIEWPORT_H
