#ifndef NEWVISI_WORKPIECEPREVIEWSIDEBARPRESENTER_H
#define NEWVISI_WORKPIECEPREVIEWSIDEBARPRESENTER_H

#include "models/OperationResult.h"
#include "models/WorkpieceData.h"

#include <QDir>
#include <QObject>
#include <optional>

class QAction;
class QMenu;

namespace newvisi {

class GeometryViewport;
class ThumbnailService;
class WorkpieceDeleteDialog;
class WorkpieceDetailsSidebar;
class WorkpieceOperationsService;
class WorkpiecePreviewController;
class WorkpieceRenameDialog;

class WorkpiecePreviewSidebarPresenter : public QObject
{
    Q_OBJECT

public:
    WorkpiecePreviewSidebarPresenter(
        GeometryViewport &viewport,
        WorkpiecePreviewController &previewController,
        WorkpieceDetailsSidebar &sidebar,
        WorkpieceOperationsService &operations,
        ThumbnailService &thumbnailService,
        QDir catalogRoot,
        QObject *parent = nullptr);
    ~WorkpiecePreviewSidebarPresenter() override;

    QMenu &contextMenu() const noexcept { return *m_contextMenu; }
    QAction &detailsAction() const noexcept { return *m_detailsAction; }
    bool isSidebarVisible() const noexcept { return m_sidebarVisible; }
    void setActive(bool active);
    void shutdown();

signals:
    void backToManagerRequested();
    void operationResult(newvisi::OperationResult result);

private:
    void setSidebarVisible(bool visible);
    void setCurrentPath(const QString &path);
    void refreshEntry();
    void requestThumbnail();
    void applyState();
    void syncMenuState();
    void openRenameDialog();
    void openDeleteDialog();
    void showOperationFailure(const QString &operation,
                              const OperationResult &result);
    void handleOperationFinished(const QString &operation,
                                 const OperationResult &result);

    GeometryViewport &m_viewport;
    WorkpiecePreviewController &m_previewController;
    WorkpieceDetailsSidebar &m_sidebar;
    WorkpieceOperationsService &m_operations;
    ThumbnailService &m_thumbnailService;
    QDir m_catalogRoot;
    QMenu *m_contextMenu = nullptr;
    QMenu *m_displayMenu = nullptr;
    QAction *m_trackballAction = nullptr;
    QAction *m_wireframeAction = nullptr;
    QAction *m_faceSelectionAction = nullptr;
    QAction *m_detailsAction = nullptr;
    WorkpieceRenameDialog *m_renameDialog = nullptr;
    WorkpieceDeleteDialog *m_deleteDialog = nullptr;
    std::optional<WorkpieceCatalogEntry> m_entry;
    QImage m_thumbnail;
    QString m_thumbnailState;
    QString m_currentPath;
    QString m_pendingOperationPath;
    bool m_sidebarVisible = false;
    bool m_active = true;
    bool m_shutdown = false;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEPREVIEWSIDEBARPRESENTER_H
