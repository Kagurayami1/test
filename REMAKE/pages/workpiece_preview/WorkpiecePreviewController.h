#ifndef NEWVISI_WORKPIECEPREVIEWCONTROLLER_H
#define NEWVISI_WORKPIECEPREVIEWCONTROLLER_H

#include "models/GeometryData.h"
#include "models/OperationResult.h"

#include <QObject>
#include <memory>

namespace newvisi {

class GeometryViewport;
class TaskExecutor;
class TaskHandle;

class WorkpiecePreviewController : public QObject
{
    Q_OBJECT

public:
    WorkpiecePreviewController(TaskExecutor &executor,
                               GeometryViewport &viewport,
                               QObject *parent = nullptr);
    ~WorkpiecePreviewController() override;

    OperationResult loadWorkpiece(const QString &path);
    OperationResult highlight(int index);
    OperationResult highlightNext();
    OperationResult showAll();
    OperationResult hideWelds();
    void cancelPendingLoad();
    void adoptPresentedPath(const QString &path);
    void clearCurrentWorkpiece();
    void shutdown();

    QString requestedPath() const { return m_requestedPath; }
    QString loadedPath() const { return m_loadedPath; }
    QString sidecarPath() const { return m_sidecarPath; }
    const QVector<WeldSeam> &welds() const noexcept { return m_welds; }
    int currentWeldIndex() const noexcept { return m_currentWeldIndex; }
    bool isLoading() const noexcept { return m_loading; }
    bool isShutdown() const noexcept { return m_shutdown; }
    OperationResult lastLoadResult() const { return m_lastLoadResult; }

signals:
    void loadStarted(QString path);
    void loadCompleted(newvisi::OperationResult result);
    void weldPresentationChanged();

private:
    struct LoadPayload;
    void finishLoad(quint64 generation,
                    const std::shared_ptr<LoadPayload> &payload,
                    const OperationResult &result);
    OperationResult ensureWeldsAvailable() const;

    TaskExecutor &m_executor;
    GeometryViewport &m_viewport;
    TaskHandle *m_loadTask = nullptr;
    QString m_requestedPath;
    QString m_loadedPath;
    QString m_sidecarPath;
    QVector<WeldSeam> m_welds;
    int m_currentWeldIndex = -1;
    int m_nextWeldIndex = 0;
    bool m_loading = false;
    bool m_shutdown = false;
    quint64 m_loadGeneration = 0;
    OperationResult m_lastLoadResult;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEPREVIEWCONTROLLER_H
