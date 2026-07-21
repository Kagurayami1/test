#ifndef NEWVISI_THUMBNAILSERVICE_H
#define NEWVISI_THUMBNAILSERVICE_H

#include "models/CancellationToken.h"
#include "models/OperationResult.h"
#include "models/WorkpieceData.h"

#include <QDir>
#include <QHash>
#include <QImage>
#include <QObject>
#include <QPointer>
#include <QSize>
#include <functional>
#include <memory>

namespace newvisi {

class TaskExecutor;
class TaskHandle;

class ThumbnailService : public QObject
{
    Q_OBJECT

public:
    using Generator = std::function<OperationResult(
        const WorkpieceCatalogEntry &, const QSize &, QImage &, const CancellationToken &)>;

    ThumbnailService(TaskExecutor &executor,
                     QDir cacheRoot,
                     QObject *parent = nullptr);
    ThumbnailService(TaskExecutor &executor,
                     QDir cacheRoot,
                     Generator generator,
                     QObject *parent = nullptr);
    ~ThumbnailService() override;

    quint64 requestThumbnail(const WorkpieceCatalogEntry &entry,
                             const QSize &size = QSize(320, 220));
    void cancelAll();
    bool hasPendingRequest(const QString &workpiecePath) const;
    const QDir &cacheRoot() const noexcept { return m_cacheRoot; }

    static QString cachePathForWorkpiece(const QDir &cacheRoot,
                                         const QString &workpiecePath);
    static OperationResult migrateCache(const QDir &cacheRoot,
                                        const QString &oldWorkpiecePath,
                                        const QString &newWorkpiecePath);
    static OperationResult removeCache(const QDir &cacheRoot,
                                       const QString &workpiecePath);

signals:
    void thumbnailReady(QString workpiecePath, QImage image, quint64 requestId);
    void thumbnailFailed(QString workpiecePath,
                         newvisi::OperationResult result,
                         quint64 requestId);

private:
    struct PendingThumbnail {
        WorkpieceCatalogEntry entry;
        QSize size;
        QImage image;
        QString cachePath;
        quint64 requestId = 0;
        quint64 generation = 0;
    };

    struct ActiveRequest {
        quint64 requestId = 0;
        QPointer<TaskHandle> handle;
    };

    static OperationResult generateDefault(const WorkpieceCatalogEntry &entry,
                                           const QSize &size,
                                           QImage &image,
                                           const CancellationToken &token);
    void completeRequest(TaskHandle *handle,
                         const std::shared_ptr<PendingThumbnail> &pending,
                         const OperationResult &result);
    QString normalizedPath(const QString &path) const;

    TaskExecutor &m_executor;
    QDir m_cacheRoot;
    Generator m_generator;
    QHash<QString, ActiveRequest> m_activeRequests;
    quint64 m_nextRequestId = 0;
    quint64 m_generation = 0;
};

} // namespace newvisi

#endif // NEWVISI_THUMBNAILSERVICE_H
