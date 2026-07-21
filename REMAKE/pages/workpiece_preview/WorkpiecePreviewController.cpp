#include "pages/workpiece_preview/WorkpiecePreviewController.h"

#include "pages/workpiece_preview/rendering/GeometryViewport.h"
#include "services/GeometryService.h"
#include "services/TaskExecutor.h"
#include "services/WorkpieceDataService.h"

#include <QFileInfo>

#include <memory>
#include <utility>

namespace newvisi {

struct WorkpiecePreviewController::LoadPayload
{
    GeometryViewport::SceneKind sceneKind = GeometryViewport::SceneKind::None;
    MeshData mesh;
    PointCloudData cloud;
    QVector<WeldSeam> welds;
    QString sidecarPath;
    bool sidecarExists = false;
    OperationResult weldResult;
    OperationResult alignmentResult;
};

WorkpiecePreviewController::WorkpiecePreviewController(
    TaskExecutor &executor, GeometryViewport &viewport, QObject *parent)
    : QObject(parent)
    , m_executor(executor)
    , m_viewport(viewport)
{
}

WorkpiecePreviewController::~WorkpiecePreviewController()
{
    shutdown();
}

OperationResult WorkpiecePreviewController::loadWorkpiece(const QString &path)
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("工件预览控制器已关闭"));
    }
    const QFileInfo info(path);
    if (!info.isFile()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("工件文件不存在：%1").arg(path));
    }
    const QString suffix = info.suffix().toLower();
    if (suffix != QStringLiteral("stl") && suffix != QStringLiteral("pcd")) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("大预览仅支持 STL/PCD"));
    }

    cancelPendingLoad();
    const quint64 generation = ++m_loadGeneration;
    const QString absolutePath = info.absoluteFilePath();
    m_requestedPath = absolutePath;
    m_sidecarPath = WorkpieceDataService().weldSidecarPath(absolutePath);
    m_welds.clear();
    m_currentWeldIndex = -1;
    m_nextWeldIndex = 0;
    m_viewport.setWelds({});
    m_loading = true;
    m_lastLoadResult = OperationResult::failure(ErrorCode::Busy,
                                                QStringLiteral("正在加载工件"));
    emit loadStarted(absolutePath);
    emit weldPresentationChanged();

    const auto payload = std::make_shared<LoadPayload>();
    m_loadTask = m_executor.submit(
        QStringLiteral("加载工件大预览：%1").arg(info.fileName()),
        [absolutePath, suffix, payload](const CancellationToken &token) {
            GeometryService geometry;
            OperationResult geometryResult;
            if (suffix == QStringLiteral("pcd")) {
                payload->sceneKind = GeometryViewport::SceneKind::PointCloud;
                geometryResult = geometry.loadPcd(absolutePath, payload->cloud,
                                                  600000, token);
            } else {
                payload->sceneKind = GeometryViewport::SceneKind::Mesh;
                geometryResult = geometry.loadStl(absolutePath, payload->mesh, token);
            }
            if (!geometryResult) return geometryResult;
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled,
                                                QStringLiteral("工件预览加载已取消"));
            }

            WorkpieceDataService workpieces;
            payload->sidecarPath = workpieces.weldSidecarPath(absolutePath);
            payload->sidecarExists = QFileInfo::exists(payload->sidecarPath);
            payload->weldResult = OperationResult::success();
            if (payload->sidecarExists) {
                payload->weldResult = workpieces.loadWeldSidecar(
                    payload->sidecarPath, payload->welds);
                if (!payload->weldResult) payload->welds.clear();
            }
            payload->alignmentResult = OperationResult::success();
            if (payload->sceneKind == GeometryViewport::SceneKind::Mesh) {
                payload->alignmentResult = geometry.alignStlMeshToReference(
                    absolutePath, payload->mesh, payload->welds, token);
                if (!payload->alignmentResult) return payload->alignmentResult;
            }
            return OperationResult::success();
        });
    connect(m_loadTask, &TaskHandle::finished, this,
            [this, generation, payload](const OperationResult &result) {
        finishLoad(generation, payload, result);
    });
    return OperationResult::success(QStringLiteral("工件预览加载已开始"));
}

void WorkpiecePreviewController::finishLoad(
    quint64 generation, const std::shared_ptr<LoadPayload> &payload,
    const OperationResult &result)
{
    if (m_shutdown || generation != m_loadGeneration) return;
    m_loadTask = nullptr;
    m_loading = false;
    if (!result) {
        m_lastLoadResult = result;
        emit loadCompleted(m_lastLoadResult);
        return;
    }

    OperationResult viewportResult;
    if (payload->sceneKind == GeometryViewport::SceneKind::PointCloud) {
        viewportResult = m_viewport.setPointCloud(std::move(payload->cloud));
    } else {
        viewportResult = m_viewport.setMesh(std::move(payload->mesh));
    }
    if (!viewportResult) {
        m_lastLoadResult = viewportResult;
        emit loadCompleted(m_lastLoadResult);
        return;
    }

    m_loadedPath = m_requestedPath;
    m_sidecarPath = payload->sidecarPath;
    m_welds = payload->welds;
    m_currentWeldIndex = -1;
    m_nextWeldIndex = 0;
    m_viewport.setWelds(m_welds);
    if (!payload->weldResult) {
        m_lastLoadResult = OperationResult::success(
            QStringLiteral("工件已加载；焊缝文件无效：%1")
                .arg(payload->weldResult.message),
            {{QStringLiteral("weldWarning"), payload->weldResult.message},
             {QStringLiteral("sidecarPath"), payload->sidecarPath}});
    } else {
        const QString sidecarState = payload->sidecarExists
            ? QStringLiteral("焊缝 %1 条").arg(m_welds.size())
            : QStringLiteral("无关联焊缝文件");
        m_lastLoadResult = OperationResult::success(
            QStringLiteral("工件已加载：%1 | %2")
                .arg(QFileInfo(m_loadedPath).completeBaseName(), sidecarState),
            {{QStringLiteral("weldCount"), m_welds.size()},
             {QStringLiteral("sidecarPath"), payload->sidecarPath}});
    }
    for (auto iterator = payload->alignmentResult.details.cbegin();
         iterator != payload->alignmentResult.details.cend(); ++iterator) {
        m_lastLoadResult.details.insert(iterator.key(), iterator.value());
    }
    emit weldPresentationChanged();
    emit loadCompleted(m_lastLoadResult);
}

OperationResult WorkpiecePreviewController::highlight(int index)
{
    OperationResult result = ensureWeldsAvailable();
    if (!result) return result;
    if (index < 0 || index >= m_welds.size()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("焊缝索引无效"));
    }
    result = m_viewport.highlightWeld(index);
    if (!result) return result;
    m_currentWeldIndex = index;
    m_nextWeldIndex = (index + 1) % m_welds.size();
    emit weldPresentationChanged();
    return OperationResult::success(
        QStringLiteral("已高亮焊缝 %1").arg(m_welds.at(index).id),
        {{QStringLiteral("index"), index}});
}

OperationResult WorkpiecePreviewController::highlightNext()
{
    OperationResult result = ensureWeldsAvailable();
    if (!result) return result;
    return highlight(m_nextWeldIndex);
}

OperationResult WorkpiecePreviewController::showAll()
{
    OperationResult result = ensureWeldsAvailable();
    if (!result) return result;
    result = m_viewport.showAllWelds();
    if (!result) return result;
    m_currentWeldIndex = -1;
    emit weldPresentationChanged();
    return OperationResult::success(
        QStringLiteral("已显示全部 %1 条焊缝").arg(m_welds.size()),
        {{QStringLiteral("weldCount"), m_welds.size()}});
}

OperationResult WorkpiecePreviewController::hideWelds()
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("工件预览控制器已关闭"));
    }
    m_viewport.hideWelds();
    m_currentWeldIndex = -1;
    emit weldPresentationChanged();
    return OperationResult::success(QStringLiteral("已隐藏焊缝高亮"));
}

OperationResult WorkpiecePreviewController::ensureWeldsAvailable() const
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("工件预览控制器已关闭"));
    }
    if (m_loading) {
        return OperationResult::failure(ErrorCode::Busy,
                                        QStringLiteral("工件仍在加载"));
    }
    if (m_welds.isEmpty()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("当前工件没有可用焊缝"));
    }
    return OperationResult::success();
}

void WorkpiecePreviewController::cancelPendingLoad()
{
    ++m_loadGeneration;
    if (m_loadTask && !m_loadTask->isFinished()) m_loadTask->cancel();
    m_loadTask = nullptr;
    m_loading = false;
}

void WorkpiecePreviewController::adoptPresentedPath(const QString &path)
{
    const QString absolutePath = QFileInfo(path).absoluteFilePath();
    if (absolutePath.isEmpty()) return;
    m_requestedPath = absolutePath;
    m_loadedPath = absolutePath;
    m_sidecarPath = WorkpieceDataService().weldSidecarPath(absolutePath);
}

void WorkpiecePreviewController::clearCurrentWorkpiece()
{
    cancelPendingLoad();
    m_requestedPath.clear();
    m_loadedPath.clear();
    m_sidecarPath.clear();
    m_welds.clear();
    m_currentWeldIndex = -1;
    m_nextWeldIndex = 0;
    m_viewport.clearScene();
    m_viewport.setWelds({});
    emit weldPresentationChanged();
}

void WorkpiecePreviewController::shutdown()
{
    if (m_shutdown) return;
    m_shutdown = true;
    cancelPendingLoad();
    m_welds.clear();
}

} // namespace newvisi
