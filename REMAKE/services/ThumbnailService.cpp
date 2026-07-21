#include "services/ThumbnailService.h"

#include "services/GeometryService.h"
#include "services/TaskExecutor.h"

#include <QCryptographicHash>
#include <QFile>
#include <QFileInfo>
#include <QTimer>
#include <memory>

namespace newvisi {

ThumbnailService::ThumbnailService(TaskExecutor &executor,
                                   QDir cacheRoot,
                                   QObject *parent)
    : ThumbnailService(executor, std::move(cacheRoot), generateDefault, parent)
{
}

ThumbnailService::ThumbnailService(TaskExecutor &executor,
                                   QDir cacheRoot,
                                   Generator generator,
                                   QObject *parent)
    : QObject(parent)
    , m_executor(executor)
    , m_cacheRoot(cacheRoot.absolutePath())
    , m_generator(std::move(generator))
{
    qRegisterMetaType<QImage>();
}

ThumbnailService::~ThumbnailService()
{
    cancelAll();
}

quint64 ThumbnailService::requestThumbnail(const WorkpieceCatalogEntry &entry,
                                           const QSize &size)
{
    if (entry.kind != WorkpieceKind::Stl || !QFileInfo(entry.filePath).isFile()) return 0;

    const QString path = normalizedPath(entry.filePath);
    auto current = m_activeRequests.find(path);
    if (current != m_activeRequests.end() && current->handle) current->handle->cancel();

    auto pending = std::make_shared<PendingThumbnail>();
    pending->entry = entry;
    pending->entry.filePath = path;
    pending->size = size.expandedTo(QSize(1, 1));
    pending->cachePath = cachePathForWorkpiece(m_cacheRoot, path);
    pending->requestId = ++m_nextRequestId;
    pending->generation = m_generation;

    const Generator generator = m_generator;
    TaskHandle *handle = m_executor.submit(
        QStringLiteral("workpiece-thumbnail-%1").arg(pending->requestId),
        [pending, generator](const CancellationToken &token) {
            const QFileInfo sourceInfo(pending->entry.filePath);
            const QFileInfo cacheInfo(pending->cachePath);
            if (cacheInfo.isFile() && cacheInfo.lastModified() >= sourceInfo.lastModified()) {
                pending->image = QImage(pending->cachePath);
                if (!pending->image.isNull()) return OperationResult::success();
            }

            OperationResult result = generator(pending->entry, pending->size,
                                               pending->image, token);
            if (!result || token.isCancellationRequested()) return result;
            if (pending->image.isNull()) {
                return OperationResult::failure(ErrorCode::InvalidFormat,
                                                QStringLiteral("缩略图生成结果为空"));
            }
            if (!QDir().mkpath(QFileInfo(pending->cachePath).absolutePath())
                || !pending->image.save(pending->cachePath, "PNG")) {
                return OperationResult::failure(
                    ErrorCode::IoError,
                    QStringLiteral("无法写入缩略图缓存：%1").arg(pending->cachePath));
            }
            return OperationResult::success({},
                                            {{QStringLiteral("cachePath"), pending->cachePath}});
        });
    m_activeRequests.insert(path, {pending->requestId, handle});
    connect(handle, &TaskHandle::finished, this,
            [this, handle, pending](const OperationResult &result) {
        completeRequest(handle, pending, result);
    });
    if (handle->isFinished()) {
        const OperationResult result = handle->result();
        QTimer::singleShot(0, this, [this, handle, pending, result] {
            completeRequest(handle, pending, result);
        });
    }
    return pending->requestId;
}

void ThumbnailService::cancelAll()
{
    ++m_generation;
    for (const ActiveRequest &request : std::as_const(m_activeRequests)) {
        if (request.handle) request.handle->cancel();
    }
    m_activeRequests.clear();
}

bool ThumbnailService::hasPendingRequest(const QString &workpiecePath) const
{
    return m_activeRequests.contains(normalizedPath(workpiecePath));
}

QString ThumbnailService::cachePathForWorkpiece(const QDir &cacheRoot,
                                                const QString &workpiecePath)
{
    const QFileInfo workpiece(workpiecePath);
    QString key = QDir::cleanPath(workpiece.absoluteFilePath());
#ifdef Q_OS_WIN
    key = key.toLower();
#endif
    const QString digest = QString::fromLatin1(
        QCryptographicHash::hash(key.toUtf8(), QCryptographicHash::Sha1).toHex().left(16));
    return QDir(cacheRoot.absolutePath()).filePath(
        QStringLiteral("%1_%2_v2.png").arg(workpiece.completeBaseName(), digest));
}

OperationResult ThumbnailService::migrateCache(const QDir &cacheRoot,
                                               const QString &oldWorkpiecePath,
                                               const QString &newWorkpiecePath)
{
    const QString oldCache = cachePathForWorkpiece(cacheRoot, oldWorkpiecePath);
    const QString newCache = cachePathForWorkpiece(cacheRoot, newWorkpiecePath);
    if (oldCache == newCache) return OperationResult::success();
    if (!QFileInfo::exists(oldCache)) {
        QFile::remove(newCache);
        return OperationResult::success();
    }
    if (!QDir().mkpath(QFileInfo(newCache).absolutePath())) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("无法创建缩略图缓存目录"));
    }
    QFile::remove(newCache);
    if (!QFile::rename(oldCache, newCache)) {
        return OperationResult::failure(ErrorCode::IoError,
                                        QStringLiteral("迁移缩略图缓存失败"));
    }
    return OperationResult::success();
}

OperationResult ThumbnailService::removeCache(const QDir &cacheRoot,
                                              const QString &workpiecePath)
{
    const QString path = cachePathForWorkpiece(cacheRoot, workpiecePath);
    if (!QFileInfo::exists(path) || QFile::remove(path)) return OperationResult::success();
    return OperationResult::failure(ErrorCode::IoError,
                                    QStringLiteral("删除缩略图缓存失败"));
}

OperationResult ThumbnailService::generateDefault(const WorkpieceCatalogEntry &entry,
                                                  const QSize &size,
                                                  QImage &image,
                                                  const CancellationToken &token)
{
    if (entry.kind != WorkpieceKind::Stl) {
        return OperationResult::failure(ErrorCode::NotIntegrated,
                                        QStringLiteral("PCD 缩略图暂不支持"));
    }
    GeometryService geometry;
    MeshData mesh;
    OperationResult result = geometry.loadStl(entry.filePath, mesh, token);
    if (!result) return result;
    if (token.isCancellationRequested()) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("缩略图任务已取消"));
    }
    image = geometry.createThumbnail(mesh, size);
    return image.isNull()
        ? OperationResult::failure(ErrorCode::InvalidFormat,
                                   QStringLiteral("无法生成 STL 缩略图"))
        : OperationResult::success();
}

void ThumbnailService::completeRequest(
    TaskHandle *handle,
    const std::shared_ptr<PendingThumbnail> &pending,
    const OperationResult &result)
{
    const QString path = normalizedPath(pending->entry.filePath);
    auto current = m_activeRequests.find(path);
    if (pending->generation != m_generation || current == m_activeRequests.end()
        || current->requestId != pending->requestId || current->handle != handle) {
        handle->deleteLater();
        return;
    }
    m_activeRequests.erase(current);
    if (result && !pending->image.isNull()) {
        emit thumbnailReady(path, pending->image, pending->requestId);
    } else if (result.code != ErrorCode::Cancelled) {
        emit thumbnailFailed(path, result, pending->requestId);
    }
    handle->deleteLater();
}

QString ThumbnailService::normalizedPath(const QString &path) const
{
    QString normalized = QFileInfo(path).absoluteFilePath();
#ifdef Q_OS_WIN
    normalized = normalized.toLower();
#endif
    return QDir::cleanPath(normalized);
}

} // namespace newvisi
