#ifndef NEWVISI_MUJOCOSCENE_H
#define NEWVISI_MUJOCOSCENE_H

#include "models/OperationResult.h"

#include <QString>
#include <cstddef>
#include <memory>
#include <vector>

namespace newvisi {

class MujocoRuntime;

class MuJoCoScene
{
public:
    enum class CameraAction { Rotate, Pan, Zoom };

    struct CameraState {
        double azimuthDegrees = 135.0;
        double elevationDegrees = -22.0;
        double distance = 2.0;
    };

    MuJoCoScene();
    ~MuJoCoScene();

    MuJoCoScene(const MuJoCoScene &) = delete;
    MuJoCoScene &operator=(const MuJoCoScene &) = delete;

    OperationResult initialize(std::shared_ptr<MujocoRuntime> runtime);
    OperationResult ensureRenderer();
    OperationResult render(int widthPixels, int heightPixels);
    void releaseRenderer();
    void abandonRenderer();
    void release();

    void moveCamera(CameraAction action, double relativeX, double relativeY);
    void resetCameraForModel(const QString &modelKey);
    void setCameraOrientation(double azimuthDegrees, double elevationDegrees);
    CameraState cameraState() const noexcept;

    bool isSceneReady() const noexcept { return m_sceneReady; }
    bool isRendererReady() const noexcept { return m_rendererReady; }
    std::shared_ptr<MujocoRuntime> runtime() const { return m_runtime; }

private:
    struct CameraAbi {
        int type = 0;
        int fixedCameraId = -1;
        int trackedBodyId = -1;
        double lookAt[3] = {0.0, 0.0, 0.0};
        double distance = 2.0;
        double azimuth = 135.0;
        double elevation = -22.0;
        int orthographic = 0;
    };

    struct RenderRectAbi {
        int left = 0;
        int bottom = 0;
        int width = 0;
        int height = 0;
    };

    class OpaqueStorage
    {
    public:
        explicit OpaqueStorage(std::size_t byteCount = 0);
        void reset();
        void *data() noexcept { return m_words.data(); }
        const void *data() const noexcept { return m_words.data(); }

    private:
        std::vector<std::max_align_t> m_words;
    };

    using DefaultCameraFunction = void (*)(void *);
    using DefaultFreeCameraFunction = void (*)(const void *, void *);
    using DefaultOptionFunction = void (*)(void *);
    using DefaultSceneFunction = void (*)(void *);
    using MakeSceneFunction = void (*)(const void *, void *, int);
    using FreeSceneFunction = void (*)(void *);
    using UpdateSceneFunction = void (*)(const void *, void *, const void *, const void *,
                                          void *, int, void *);
    using MoveCameraFunction = void (*)(const void *, int, double, double,
                                        const void *, void *);
    using DefaultContextFunction = void (*)(void *);
    using MakeContextFunction = void (*)(const void *, void *, int);
    using FreeContextFunction = void (*)(void *);
    using RenderFunction = void (*)(RenderRectAbi, void *, const void *);
    using GetErrorFunction = int (*)();

    OperationResult resolveRendererApi();
    void releaseSceneStorage();

    static constexpr std::size_t OptionStorageBytes = 64 * 1024;
    static constexpr std::size_t SceneStorageBytes = 128 * 1024;
    static constexpr std::size_t ContextStorageBytes = 1024 * 1024;

    std::shared_ptr<MujocoRuntime> m_runtime;
    CameraAbi m_camera;
    OpaqueStorage m_option;
    OpaqueStorage m_scene;
    OpaqueStorage m_context;
    bool m_sceneReady = false;
    bool m_rendererReady = false;

    DefaultCameraFunction m_defaultCamera = nullptr;
    DefaultFreeCameraFunction m_defaultFreeCamera = nullptr;
    DefaultOptionFunction m_defaultOption = nullptr;
    DefaultSceneFunction m_defaultScene = nullptr;
    MakeSceneFunction m_makeScene = nullptr;
    FreeSceneFunction m_freeScene = nullptr;
    UpdateSceneFunction m_updateScene = nullptr;
    MoveCameraFunction m_moveCamera = nullptr;
    DefaultContextFunction m_defaultContext = nullptr;
    MakeContextFunction m_makeContext = nullptr;
    FreeContextFunction m_freeContext = nullptr;
    RenderFunction m_render = nullptr;
    GetErrorFunction m_getError = nullptr;
};

} // namespace newvisi

#endif // NEWVISI_MUJOCOSCENE_H
