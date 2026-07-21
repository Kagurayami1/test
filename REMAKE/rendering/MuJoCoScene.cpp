#include "rendering/MuJoCoScene.h"

#include "rendering/MujocoRuntime.h"

#include <QtGlobal>

#include <algorithm>
#include <cmath>
#include <limits>

namespace newvisi {
namespace {

constexpr int AllGeometryCategories = 7;
constexpr int FontScale150Percent = 150;
constexpr int MaxSceneGeometryCount = 10000;
constexpr int MouseRotateVertical = 1;
constexpr int MouseMoveHorizontal = 4;
constexpr int MouseZoom = 5;

// Public MuJoCo 3.10 ABI prefix used only to reproduce the old mainline's
// camera framing from the visible geometry positions. Other runtime versions
// retain mjv_defaultFreeCamera framing rather than guessing a changed stride.
struct GeomAbiV310
{
    int type;
    int dataId;
    int objectType;
    int objectId;
    int category;
    int materialId;
    int textureCoordinates;
    int segmentationId;
    float size[3];
    float position[3];
    float matrix[9];
    float rgba[4];
    float emission;
    float specular;
    float shininess;
    float reflectance;
    char label[100];
    float cameraDistance;
    float modelBoundingRadius;
    unsigned char transparent;
};

struct ScenePrefixAbiV310
{
    int maximumGeometryCount;
    int geometryCount;
    GeomAbiV310 *geometries;
};

static_assert(sizeof(GeomAbiV310) == 236);

template<typename Function>
Function resolved(MujocoRuntime &runtime, const char *name)
{
    return reinterpret_cast<Function>(runtime.resolve(name));
}

} // namespace

MuJoCoScene::OpaqueStorage::OpaqueStorage(std::size_t byteCount)
    : m_words((byteCount + sizeof(std::max_align_t) - 1) / sizeof(std::max_align_t))
{
    reset();
}

void MuJoCoScene::OpaqueStorage::reset()
{
    std::fill(m_words.begin(), m_words.end(), std::max_align_t{});
}

MuJoCoScene::MuJoCoScene()
    : m_option(OptionStorageBytes)
    , m_scene(SceneStorageBytes)
    , m_context(ContextStorageBytes)
{
}

MuJoCoScene::~MuJoCoScene()
{
    // GL resources should normally be released by the owning viewport while
    // its context is current. If that context is already gone, the platform
    // owns those GL allocations; abandon their handles but still release the
    // CPU scene and runtime deterministically.
    if (m_rendererReady) abandonRenderer();
    releaseSceneStorage();
}

OperationResult MuJoCoScene::resolveRendererApi()
{
    if (!m_runtime) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 运行时不存在"));
    }
    const QString version = m_runtime->versionString();
    if (version.isEmpty() || !version.startsWith(QStringLiteral("3."))) {
        return OperationResult::failure(
            ErrorCode::NotIntegrated,
            QStringLiteral("MuJoCo OpenGL 视口需要 3.x 运行库，当前版本：%1")
                .arg(version.isEmpty() ? QStringLiteral("未知") : version));
    }

    m_defaultCamera = resolved<DefaultCameraFunction>(*m_runtime, "mjv_defaultCamera");
    m_defaultFreeCamera = resolved<DefaultFreeCameraFunction>(*m_runtime, "mjv_defaultFreeCamera");
    m_defaultOption = resolved<DefaultOptionFunction>(*m_runtime, "mjv_defaultOption");
    m_defaultScene = resolved<DefaultSceneFunction>(*m_runtime, "mjv_defaultScene");
    m_makeScene = resolved<MakeSceneFunction>(*m_runtime, "mjv_makeScene");
    m_freeScene = resolved<FreeSceneFunction>(*m_runtime, "mjv_freeScene");
    m_updateScene = resolved<UpdateSceneFunction>(*m_runtime, "mjv_updateScene");
    m_moveCamera = resolved<MoveCameraFunction>(*m_runtime, "mjv_moveCamera");
    m_defaultContext = resolved<DefaultContextFunction>(*m_runtime, "mjr_defaultContext");
    m_makeContext = resolved<MakeContextFunction>(*m_runtime, "mjr_makeContext");
    m_freeContext = resolved<FreeContextFunction>(*m_runtime, "mjr_freeContext");
    m_render = resolved<RenderFunction>(*m_runtime, "mjr_render");
    m_getError = resolved<GetErrorFunction>(*m_runtime, "mjr_getError");

    if (!m_defaultCamera || !m_defaultFreeCamera || !m_defaultOption
        || !m_defaultScene || !m_makeScene || !m_freeScene || !m_updateScene
        || !m_moveCamera || !m_defaultContext || !m_makeContext
        || !m_freeContext || !m_render || !m_getError) {
        return OperationResult::failure(
            ErrorCode::BackendError,
            QStringLiteral("MuJoCo 运行库缺少 OpenGL 可视化 API"),
            {{QStringLiteral("version"), version},
             {QStringLiteral("library"), m_runtime->loadedLibraryPath()}});
    }
    return OperationResult::success({}, {{QStringLiteral("version"), version}});
}

OperationResult MuJoCoScene::initialize(std::shared_ptr<MujocoRuntime> runtime)
{
    if (!runtime || !runtime->hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未加载"));
    }
    if (m_sceneReady || m_rendererReady) {
        return OperationResult::failure(ErrorCode::Busy,
                                        QStringLiteral("MuJoCo 场景已经初始化"));
    }

    m_runtime = std::move(runtime);
    OperationResult result = resolveRendererApi();
    if (!result) {
        m_runtime.reset();
        return result;
    }

    m_option.reset();
    m_scene.reset();
    m_context.reset();
    m_camera = CameraAbi{};
    m_defaultCamera(&m_camera);
    m_defaultFreeCamera(m_runtime->modelHandle(), &m_camera);
    m_camera.azimuth = 135.0;
    m_camera.elevation = -22.0;
    m_defaultOption(m_option.data());
    m_defaultScene(m_scene.data());
    m_makeScene(m_runtime->modelHandle(), m_scene.data(), MaxSceneGeometryCount);
    m_sceneReady = true;
    return OperationResult::success();
}

OperationResult MuJoCoScene::ensureRenderer()
{
    if (!m_sceneReady || !m_runtime || !m_runtime->hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 场景尚未初始化"));
    }
    if (m_rendererReady) return OperationResult::success();

    m_context.reset();
    m_defaultContext(m_context.data());
    m_makeContext(m_runtime->modelHandle(), m_context.data(), FontScale150Percent);
    const int glError = m_getError();
    if (glError != 0) {
        m_freeContext(m_context.data());
        m_context.reset();
        return OperationResult::failure(
            ErrorCode::BackendError,
            QStringLiteral("MuJoCo OpenGL 上下文初始化失败：GL error 0x%1")
                .arg(glError, 0, 16));
    }
    m_rendererReady = true;
    return OperationResult::success();
}

OperationResult MuJoCoScene::render(int widthPixels, int heightPixels)
{
    if (widthPixels <= 0 || heightPixels <= 0) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("OpenGL 视口尺寸无效"));
    }
    OperationResult result = ensureRenderer();
    if (!result) return result;

    m_updateScene(m_runtime->modelHandle(), m_runtime->dataHandle(),
                  m_option.data(), nullptr, &m_camera,
                  AllGeometryCategories, m_scene.data());
    const int geometryCount = static_cast<const int *>(m_scene.data())[1];
    if (geometryCount <= 0) {
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("MuJoCo 场景没有可渲染几何体"));
    }
    const RenderRectAbi viewport{0, 0, widthPixels, heightPixels};
    // Qt may leave a benign GL flag while rebuilding a hidden widget's
    // backing FBO. Drain pre-existing flags so diagnostics only report the
    // MuJoCo render call below.
    while (m_getError() != 0) {
    }
    m_render(viewport, m_scene.data(), m_context.data());
    const int glError = m_getError();
    if (glError != 0) {
        return OperationResult::failure(
            ErrorCode::BackendError,
            QStringLiteral("MuJoCo OpenGL 渲染失败：GL error 0x%1")
                .arg(glError, 0, 16));
    }
    return OperationResult::success();
}

void MuJoCoScene::releaseRenderer()
{
    if (!m_rendererReady) return;
    if (m_freeContext) m_freeContext(m_context.data());
    m_context.reset();
    m_rendererReady = false;
}

void MuJoCoScene::abandonRenderer()
{
    if (!m_rendererReady) return;
    m_context.reset();
    m_rendererReady = false;
}

void MuJoCoScene::releaseSceneStorage()
{
    if (m_sceneReady && m_freeScene) m_freeScene(m_scene.data());
    m_scene.reset();
    m_sceneReady = false;
    m_runtime.reset();
}

void MuJoCoScene::release()
{
    releaseRenderer();
    releaseSceneStorage();
}

void MuJoCoScene::moveCamera(CameraAction action, double relativeX, double relativeY)
{
    if (!m_sceneReady || !m_moveCamera || !m_runtime) return;
    int mouseAction = MouseRotateVertical;
    switch (action) {
    case CameraAction::Rotate: mouseAction = MouseRotateVertical; break;
    case CameraAction::Pan: mouseAction = MouseMoveHorizontal; break;
    case CameraAction::Zoom: mouseAction = MouseZoom; break;
    }
    m_moveCamera(m_runtime->modelHandle(), mouseAction, relativeX, relativeY,
                 m_scene.data(), &m_camera);
    m_camera.distance = std::clamp(m_camera.distance, 0.12, 12.0);
}

void MuJoCoScene::resetCameraForModel(const QString &modelKey)
{
    if (!m_sceneReady || !m_runtime) return;
    const bool quadruped = modelKey == QStringLiteral("go2")
                           || modelKey == QStringLiteral("spot");
    m_camera.azimuth = quadruped ? 90.0 : 135.0;
    m_camera.elevation = quadruped ? -15.0 : -22.0;

    if (m_runtime->versionString() != QStringLiteral("3.10.0")) {
        m_camera.distance = std::max(m_camera.distance, quadruped ? 3.0 : 1.8);
        m_camera.lookAt[2] = std::max(m_camera.lookAt[2], quadruped ? 0.45 : 0.22);
        return;
    }

    m_updateScene(m_runtime->modelHandle(), m_runtime->dataHandle(),
                  m_option.data(), nullptr, &m_camera,
                  AllGeometryCategories, m_scene.data());
    const auto *scene = static_cast<const ScenePrefixAbiV310 *>(m_scene.data());
    if (!scene->geometries || scene->geometryCount <= 0
        || scene->geometryCount > scene->maximumGeometryCount) {
        return;
    }

    double minimum[3] = {std::numeric_limits<double>::infinity(),
                         std::numeric_limits<double>::infinity(),
                         std::numeric_limits<double>::infinity()};
    double maximum[3] = {-std::numeric_limits<double>::infinity(),
                         -std::numeric_limits<double>::infinity(),
                         -std::numeric_limits<double>::infinity()};
    int validGeometryCount = 0;
    for (int index = 0; index < scene->geometryCount; ++index) {
        const GeomAbiV310 &geometry = scene->geometries[index];
        bool finite = true;
        for (int axis = 0; axis < 3; ++axis) {
            finite &= std::isfinite(geometry.position[axis]);
        }
        if (!finite) continue;
        ++validGeometryCount;
        for (int axis = 0; axis < 3; ++axis) {
            minimum[axis] = std::min(minimum[axis], double(geometry.position[axis]));
            maximum[axis] = std::max(maximum[axis], double(geometry.position[axis]));
        }
    }
    if (validGeometryCount == 0) return;

    double diagonalSquared = 0.0;
    for (int axis = 0; axis < 3; ++axis) {
        m_camera.lookAt[axis] = (minimum[axis] + maximum[axis]) * 0.5;
        const double extent = maximum[axis] - minimum[axis];
        diagonalSquared += extent * extent;
    }
    double radius = std::sqrt(diagonalSquared) * 0.5;
    if (!std::isfinite(radius) || radius < 0.05) radius = 0.5;
    const double desiredDistance = std::max(radius * (quadruped ? 4.4 : 4.2),
                                            quadruped ? 3.0 : 1.8);
    m_camera.distance = std::clamp(desiredDistance, 0.12, 12.0);
    m_camera.lookAt[2] = std::max(m_camera.lookAt[2], quadruped ? 0.45 : 0.22);
}

void MuJoCoScene::setCameraOrientation(double azimuthDegrees,
                                       double elevationDegrees)
{
    if (!std::isfinite(azimuthDegrees) || !std::isfinite(elevationDegrees)) return;
    m_camera.azimuth = azimuthDegrees;
    m_camera.elevation = std::clamp(elevationDegrees, -89.0, 89.0);
}

MuJoCoScene::CameraState MuJoCoScene::cameraState() const noexcept
{
    return {m_camera.azimuth, m_camera.elevation, m_camera.distance};
}

} // namespace newvisi
