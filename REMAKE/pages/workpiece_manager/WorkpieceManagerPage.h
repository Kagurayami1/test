#ifndef NEWVISI_WORKPIECEMANAGERPAGE_H
#define NEWVISI_WORKPIECEMANAGERPAGE_H

#include "pages/workpiece_manager/WorkpieceCommandController.h"
#include "shell/IPageLifecycle.h"

#include <QDir>
#include <QWidget>

namespace Ui { class WorkpieceManagerPage; }

class QItemSelectionModel;
class QResizeEvent;

namespace newvisi {

class TaskExecutor;
class ThumbnailService;
class WorkpieceOperationsService;
class WorkpieceManagerController;
class WorkpieceDetailsSidebar;
class WorkpieceDeleteDialog;
class WorkpieceRenameDialog;
struct WorkpieceCatalogEntry;

class WorkpieceManagerPage : public QWidget, public IPageLifecycle
{
    Q_OBJECT

public:
    explicit WorkpieceManagerPage(QWidget *parent = nullptr);
    WorkpieceManagerPage(TaskExecutor &executor,
                         const QDir &catalogRoot,
                         QWidget *parent = nullptr);
    WorkpieceManagerPage(TaskExecutor &executor,
                         const QDir &catalogRoot,
                         const QDir &thumbnailCacheRoot,
                         QWidget *parent = nullptr);
    WorkpieceManagerPage(TaskExecutor &executor,
                         WorkpieceOperationsService &operations,
                         ThumbnailService &thumbnailService,
                         QWidget *parent = nullptr);
    ~WorkpieceManagerPage() override;

    OperationResult onPageActivated() override;
    void onPageDeactivated() override;
    OperationResult refreshCatalog(const QString &preferredSelectionPath = {});

    WorkpieceManagerController &controller() noexcept;
    WorkpieceCommandController &commandController() noexcept;
    ThumbnailService &thumbnailService() noexcept;
    QString selectedPath() const;
    bool isScanning() const;

signals:
    void previewRequested(QString workpiecePath);

protected:
    void resizeEvent(QResizeEvent *event) override;

private:
    void initialize(TaskExecutor &executor,
                    const QDir &catalogRoot,
                    const QDir &thumbnailCacheRoot,
                    WorkpieceOperationsService *operations = nullptr,
                    ThumbnailService *thumbnailService = nullptr);
    void connectUi();
    void synchronizeSelection();
    void synchronizeCategorySelection();
    void updateCatalogPresentation();
    void updateDetails();
    void setDetailPanelVisible(bool visible);
    void updateBusyPresentation(bool scanning);
    void updateOperationActions();
    void requestVisibleThumbnails();
    void requestThumbnail(const WorkpieceCatalogEntry &entry);
    void importFromDialog();
    void openRenameDialog();
    void openDeleteDialog();
    void showOperationFailure(const QString &operation, const OperationResult &result);
    void requestSelectedPreview();

    Ui::WorkpieceManagerPage *ui;
    WorkpieceManagerController *m_controller = nullptr;
    WorkpieceCommandController *m_commandController = nullptr;
    ThumbnailService *m_thumbnailService = nullptr;
    WorkpieceDetailsSidebar *m_detailsSidebar = nullptr;
    WorkpieceRenameDialog *m_renameDialog = nullptr;
    WorkpieceDeleteDialog *m_deleteDialog = nullptr;
    QItemSelectionModel *m_selectionModel = nullptr;
    bool m_detailPanelOpen = false;
    bool m_syncingCategorySelection = false;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEMANAGERPAGE_H
