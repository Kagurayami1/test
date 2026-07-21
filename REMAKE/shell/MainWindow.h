#ifndef NEWVISI_MAINWINDOW_H
#define NEWVISI_MAINWINDOW_H

#include "models/OperationResult.h"
#include "models/PageId.h"

#include <QMainWindow>
#include <QPointer>

class QCloseEvent;
class QWidget;

namespace Ui { class MainWindow; }

namespace newvisi {

class AppContext;
class AIAssistDialog;
class NavigationController;
class PageRegistry;
class ThumbnailService;
class WorkpieceOperationsService;
class WorkpiecePreviewPage;
class WindowChromeController;

class MainWindow : public QMainWindow
{
    Q_OBJECT

public:
    explicit MainWindow(AppContext &context, QWidget *parent = nullptr);
    ~MainWindow() override;

    OperationResult showPage(PageId id);
    OperationResult showPageKey(const QString &pageKey);
    OperationResult setPersistentWorkpiecePreviewPage(QWidget *page);
    OperationResult showWorkpiecePreview();
    OperationResult openWorkpiecePreview(const QString &path);
    OperationResult showMainShell();
    QString currentPageKey() const;
    bool isWorkpiecePreviewVisible() const noexcept { return m_previewActive; }
    WorkpiecePreviewPage *workpiecePreviewPage() const noexcept
    {
        return m_workpiecePreviewPage;
    }
    PageRegistry &pageRegistry() noexcept;

protected:
    void closeEvent(QCloseEvent *event) override;

private:
    void registerPages();
    void connectNavigation();
    void installWorkpiecePreviewPage();
    void presentWorkpiecePreview(const QString &path);
    void handlePageActivated(const QString &pageKey, PageId id, QWidget *host);
    OperationResult activatePreviewLifecycle();
    void deactivatePreviewLifecycle();
    QWidget *hostFor(PageId id) const;
    void showVisibleError(const QString &message);
    void showAiAssistDialog();

    Ui::MainWindow *ui;
    AppContext &m_context;
    PageRegistry *m_registry;
    NavigationController *m_navigation;
    WindowChromeController *m_windowChrome;
    QWidget *m_previewPage = nullptr;
    WorkpiecePreviewPage *m_workpiecePreviewPage = nullptr;
    WorkpieceOperationsService *m_workpieceOperations = nullptr;
    ThumbnailService *m_workpieceThumbnails = nullptr;
    QPointer<AIAssistDialog> m_aiAssistDialog;
    bool m_previewActive = false;
    bool m_shutdownStarted = false;
};

} // namespace newvisi

#endif // NEWVISI_MAINWINDOW_H
