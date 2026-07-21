#ifndef NEWVISI_WORKPIECEOPERATIONSSERVICE_H
#define NEWVISI_WORKPIECEOPERATIONSSERVICE_H

#include "models/CancellationToken.h"
#include "models/OperationResult.h"
#include "models/WorkpieceData.h"

#include <QDir>
#include <QObject>
#include <QPointer>
#include <functional>
#include <memory>

namespace newvisi {

class TaskExecutor;
class TaskHandle;

// Page-independent asynchronous file commands shared by manager and preview.
class WorkpieceOperationsService : public QObject
{
    Q_OBJECT

public:
    WorkpieceOperationsService(TaskExecutor &executor,
                               QDir catalogRoot,
                               QDir thumbnailCacheRoot,
                               QObject *parent = nullptr);
    ~WorkpieceOperationsService() override;

    OperationResult importWorkpiece(const QString &sourcePath,
                                    const QString &category = {},
                                    const QString &subcategory = {});
    OperationResult renameWorkpiece(const WorkpieceCatalogEntry &entry,
                                    const QString &newName);
    OperationResult deleteWorkpiece(const WorkpieceCatalogEntry &entry);
    void cancelActiveOperation();

    bool isBusy() const noexcept { return !m_activeHandle.isNull(); }
    const QDir &catalogRoot() const noexcept { return m_catalogRoot; }
    const QDir &thumbnailCacheRoot() const noexcept { return m_thumbnailCacheRoot; }

signals:
    void operationStateChanged(bool busy);
    void operationFinished(QString operation, newvisi::OperationResult result);
    void catalogRefreshRequested(QString preferredSelectionPath);

private:
    struct PendingOperation {
        QString operation;
        QString preferredSelectionPath;
        quint64 generation = 0;
    };

    OperationResult beginOperation(
        const QString &operation,
        const std::shared_ptr<PendingOperation> &pending,
        std::function<OperationResult(const CancellationToken &)> task);
    void completeOperation(TaskHandle *handle,
                           const std::shared_ptr<PendingOperation> &pending,
                           const OperationResult &result);

    TaskExecutor &m_executor;
    QDir m_catalogRoot;
    QDir m_thumbnailCacheRoot;
    QPointer<TaskHandle> m_activeHandle;
    quint64 m_generation = 0;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEOPERATIONSSERVICE_H
