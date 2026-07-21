#include "services/WorkpieceOperationsService.h"

#include "services/TaskExecutor.h"
#include "services/ThumbnailService.h"
#include "services/WorkpieceDataService.h"

#include <QFileInfo>
#include <QTimer>
#include <utility>

namespace newvisi {

WorkpieceOperationsService::WorkpieceOperationsService(TaskExecutor &executor,
                                                       QDir catalogRoot,
                                                       QDir thumbnailCacheRoot,
                                                       QObject *parent)
    : QObject(parent)
    , m_executor(executor)
    , m_catalogRoot(catalogRoot.absolutePath())
    , m_thumbnailCacheRoot(thumbnailCacheRoot.absolutePath())
{
}

WorkpieceOperationsService::~WorkpieceOperationsService()
{
    cancelActiveOperation();
}

OperationResult WorkpieceOperationsService::importWorkpiece(
    const QString &sourcePath, const QString &category, const QString &subcategory)
{
    if (sourcePath.trimmed().isEmpty()) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("已取消选择导入文件"));
    }
    auto pending = std::make_shared<PendingOperation>();
    pending->operation = QStringLiteral("导入");
    const QDir catalogRoot = m_catalogRoot;
    return beginOperation(
        pending->operation, pending,
        [pending, sourcePath, catalogRoot, category, subcategory](
            const CancellationToken &token) {
            WorkpieceDataService service;
            QString importedPath;
            OperationResult result = service.importWorkpiece(
                sourcePath, catalogRoot, category, subcategory, importedPath, token);
            if (result) pending->preferredSelectionPath = importedPath;
            return result;
        });
}

OperationResult WorkpieceOperationsService::renameWorkpiece(
    const WorkpieceCatalogEntry &entry, const QString &newName)
{
    auto pending = std::make_shared<PendingOperation>();
    pending->operation = QStringLiteral("重命名");
    const QDir cacheRoot = m_thumbnailCacheRoot;
    return beginOperation(
        pending->operation, pending,
        [pending, entry, newName, cacheRoot](const CancellationToken &token) {
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled,
                                                QStringLiteral("工件重命名已取消"));
            }
            WorkpieceDataService service;
            QString renamedPath;
            OperationResult result = service.renameWorkpiece(entry.filePath, newName,
                                                              renamedPath);
            if (!result) return result;
            const OperationResult cacheResult = ThumbnailService::migrateCache(
                cacheRoot, entry.filePath, renamedPath);
            if (!cacheResult) {
                result.details.insert(QStringLiteral("cacheWarning"), cacheResult.message);
            }
            pending->preferredSelectionPath = renamedPath;
            return result;
        });
}

OperationResult WorkpieceOperationsService::deleteWorkpiece(
    const WorkpieceCatalogEntry &entry)
{
    auto pending = std::make_shared<PendingOperation>();
    pending->operation = QStringLiteral("删除");
    const QDir cacheRoot = m_thumbnailCacheRoot;
    return beginOperation(
        pending->operation, pending,
        [entry, cacheRoot](const CancellationToken &token) {
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled,
                                                QStringLiteral("工件删除已取消"));
            }
            WorkpieceDataService service;
            OperationResult result = service.deleteWorkpiece(entry.filePath);
            if (!result) return result;
            const OperationResult cacheResult = ThumbnailService::removeCache(
                cacheRoot, entry.filePath);
            if (!cacheResult) {
                result.details.insert(QStringLiteral("cacheWarning"), cacheResult.message);
            }
            return result;
        });
}

void WorkpieceOperationsService::cancelActiveOperation()
{
    if (m_activeHandle) m_activeHandle->cancel();
}

OperationResult WorkpieceOperationsService::beginOperation(
    const QString &operation,
    const std::shared_ptr<PendingOperation> &pending,
    std::function<OperationResult(const CancellationToken &)> task)
{
    if (m_activeHandle) {
        return OperationResult::failure(ErrorCode::Busy,
                                        QStringLiteral("已有工件操作正在执行"));
    }
    pending->generation = ++m_generation;
    TaskHandle *handle = m_executor.submit(
        QStringLiteral("workpiece-%1").arg(operation), std::move(task));
    m_activeHandle = handle;
    emit operationStateChanged(true);
    connect(handle, &TaskHandle::finished, this,
            [this, handle, pending](const OperationResult &result) {
        completeOperation(handle, pending, result);
    });
    if (handle->isFinished()) {
        const OperationResult result = handle->result();
        QTimer::singleShot(0, this, [this, handle, pending, result] {
            completeOperation(handle, pending, result);
        });
    }
    return OperationResult::success(QStringLiteral("工件%1已启动").arg(operation));
}

void WorkpieceOperationsService::completeOperation(
    TaskHandle *handle,
    const std::shared_ptr<PendingOperation> &pending,
    const OperationResult &result)
{
    if (handle != m_activeHandle || pending->generation != m_generation) {
        handle->deleteLater();
        return;
    }
    m_activeHandle.clear();
    emit operationStateChanged(false);
    if (result) emit catalogRefreshRequested(pending->preferredSelectionPath);
    emit operationFinished(pending->operation, result);
    handle->deleteLater();
}

} // namespace newvisi
