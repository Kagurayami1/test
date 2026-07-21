#ifndef NEWVISI_WORKPIECEPREVIEWPAGE_H
#define NEWVISI_WORKPIECEPREVIEWPAGE_H

#include "shell/IPageLifecycle.h"

#include <QWidget>

namespace Ui { class WorkpiecePreviewPage; }
class QResizeEvent;

namespace newvisi {

class AppLogService;
class AppStatusModel;
class GeometryViewport;
class TaskExecutor;
class ThumbnailService;
class WorkpieceOperationsService;
class WorkpiecePreviewController;
class WorkpiecePreviewSidebarPresenter;
class WorkpieceViewportPresenter;

class WorkpiecePreviewPage : public QWidget, public IPageLifecycle
{
    Q_OBJECT

public:
    WorkpiecePreviewPage(TaskExecutor &executor,
                         AppStatusModel &status,
                         AppLogService &log,
                         QWidget *parent = nullptr);
    WorkpiecePreviewPage(TaskExecutor &executor,
                         AppStatusModel &status,
                         AppLogService &log,
                         WorkpieceOperationsService &operations,
                         ThumbnailService &thumbnailService,
                         QWidget *parent = nullptr);
    ~WorkpiecePreviewPage() override;

    OperationResult presentWorkpiece(const QString &path);
    OperationResult onPageActivated() override;
    void onPageDeactivated() override;
    void shutdown();

    WorkpiecePreviewController &controller() noexcept;
    GeometryViewport &viewport() noexcept;
    WorkpieceViewportPresenter &viewportPresenter() noexcept;
    void setWindowMaximized(bool maximized);
    bool isShutdown() const noexcept { return m_shutdown; }
    int activationCount() const noexcept { return m_activationCount; }
    int deactivationCount() const noexcept { return m_deactivationCount; }

signals:
    void backRequested();
    void minimizeRequested();
    void maximizeRequested();
    void closeRequested();
    void dragRequested();

protected:
    bool eventFilter(QObject *watched, QEvent *event) override;
    void resizeEvent(QResizeEvent *event) override;

private:
    void finishInitialization(TaskExecutor &executor,
                              AppStatusModel &status,
                              WorkpieceOperationsService &operations,
                              ThumbnailService &thumbnailService);
    void connectUi(AppStatusModel &status);
    void updateWorkpieceMetadata(const QString &path);
    void updateWeldPresentation();
    void showActionResult(const OperationResult &result);
    void handleLoadCompleted(const OperationResult &result);
    void positionCenteredTitle();

    Ui::WorkpiecePreviewPage *ui;
    AppLogService &m_log;
    WorkpiecePreviewController *m_controller;
    WorkpieceOperationsService *m_operations = nullptr;
    ThumbnailService *m_thumbnailService = nullptr;
    WorkpiecePreviewSidebarPresenter *m_sidebarPresenter = nullptr;
    WorkpieceViewportPresenter *m_viewportPresenter = nullptr;
    bool m_shutdown = false;
    int m_activationCount = 0;
    int m_deactivationCount = 0;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEPREVIEWPAGE_H
