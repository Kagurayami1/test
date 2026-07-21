#include "shell/MainWindow.h"

#include "app/AppContext.h"
#include "dialogs/AIAssistDialog.h"
#include "pages/device_management/DeviceManagementPage.h"
#include "pages/global_params/GlobalParamsPage.h"
#include "pages/production_report/ProductionReportPage.h"
#include "pages/task_execution/TaskExecutionPage.h"
#include "pages/workpiece_manager/WorkpieceManagerPage.h"
#include "pages/workpiece_preview/WorkpiecePreviewPage.h"
#include "services/AppLogService.h"
#include "services/ThumbnailService.h"
#include "services/WorkpieceOperationsService.h"
#include "shell/GlobalParamsMenu.h"
#include "shell/IPageLifecycle.h"
#include "shell/MainToolBar.h"
#include "shell/NavigationController.h"
#include "shell/PageRegistry.h"
#include "shell/StatusBar.h"
#include "shell/TitleBar.h"
#include "shell/WindowChromeController.h"
#include "ui_MainWindow.h"

#include <QCloseEvent>
#include <QLayout>
#include <QWindow>

namespace newvisi {
namespace {

QDir workpieceCatalogRoot(AppContext &context)
{
    const QString configuredRoot = qEnvironmentVariable("NEWVISI_WORKPIECE_ROOT").trimmed();
    return configuredRoot.isEmpty()
        ? QDir(context.resources().runtimePath(QStringLiteral("workpieces"), false))
        : QDir(configuredRoot);
}

QDir workpieceThumbnailRoot(AppContext &context)
{
    const QString configuredRoot = qEnvironmentVariable(
        "NEWVISI_WORKPIECE_THUMBNAIL_ROOT").trimmed();
    return configuredRoot.isEmpty()
        ? QDir(context.resources().runtimePath(QStringLiteral("workpiece-thumbnails"), false))
        : QDir(configuredRoot);
}

} // namespace

MainWindow::MainWindow(AppContext &context, QWidget *parent)
    : QMainWindow(parent)
    , ui(new Ui::MainWindow)
    , m_context(context)
    , m_registry(new PageRegistry(this))
    , m_navigation(nullptr)
    , m_windowChrome(nullptr)
{
    ui->setupUi(this);
    ui->titleBarFrame->initialize(m_context.status());
    ui->statusBarFrame->initialize(m_context.status());
    ui->mainToolbarFrame->initialize();
    ui->globalParamsOverlay->initialize();
    connect(ui->titleBarFrame, &TitleBar::aiAssistRequested,
            this, &MainWindow::showAiAssistDialog);
    m_windowChrome = new WindowChromeController(*this, *ui->titleBarFrame,
                                                 ui->windowMinimizeButton,
                                                 ui->windowMaximizeButton,
                                                 ui->windowCloseButton);
    registerPages();
    m_navigation = new NavigationController(
        *m_registry, [this](PageId id) { return hostFor(id); }, this);
    connectNavigation();
    connect(m_registry, &PageRegistry::visibleError, this, &MainWindow::showVisibleError);
    connect(m_navigation, &NavigationController::visibleError,
            this, &MainWindow::showVisibleError);
    connect(m_navigation, &NavigationController::pageActivated,
            this, &MainWindow::handlePageActivated);
    m_workpieceOperations = new WorkpieceOperationsService(
        m_context.tasks(), workpieceCatalogRoot(m_context),
        workpieceThumbnailRoot(m_context), this);
    m_workpieceThumbnails = new ThumbnailService(
        m_context.tasks(), workpieceThumbnailRoot(m_context), this);
    installWorkpiecePreviewPage();
    showPageKey(QStringLiteral("task-exec"));
}

MainWindow::~MainWindow()
{
    delete ui;
}

PageRegistry &MainWindow::pageRegistry() noexcept
{
    return *m_registry;
}

void MainWindow::registerPages()
{
    m_registry->registerPage({PageId::TaskExecution, pageIdTitle(PageId::TaskExecution),
                              [this](QWidget *parent) {
                                  return new TaskExecutionPage(m_context.status(),
                                                               m_context.log(),
                                                               m_context.runtimeEvents(),
                                                               parent);
                              }});
    m_registry->registerPage({PageId::WorkpieceManager, pageIdTitle(PageId::WorkpieceManager),
                              [this](QWidget *parent) {
                                  auto *page = new WorkpieceManagerPage(
                                      m_context.tasks(), *m_workpieceOperations,
                                      *m_workpieceThumbnails, parent);
                                  connect(page, &WorkpieceManagerPage::previewRequested,
                                          this, &MainWindow::presentWorkpiecePreview);
                                  return page;
                              }});
    m_registry->registerPage({PageId::DeviceManagement, pageIdTitle(PageId::DeviceManagement),
                              [](QWidget *parent) { return new DeviceManagementPage(parent); }});
    m_registry->registerPage({PageId::GlobalParams, pageIdTitle(PageId::GlobalParams),
                              [](QWidget *parent) { return new GlobalParamsPage(parent); }});
    m_registry->registerPage({PageId::ProductionReport, pageIdTitle(PageId::ProductionReport),
                              [](QWidget *parent) { return new ProductionReportPage(parent); }});
}

void MainWindow::installWorkpiecePreviewPage()
{
    m_workpiecePreviewPage = new WorkpiecePreviewPage(
        m_context.tasks(), m_context.status(), m_context.log(),
        *m_workpieceOperations, *m_workpieceThumbnails);
    const OperationResult installed = setPersistentWorkpiecePreviewPage(
        m_workpiecePreviewPage);
    if (!installed) {
        showVisibleError(installed.message);
        return;
    }
    connect(m_workpiecePreviewPage, &WorkpiecePreviewPage::backRequested,
            this, [this] { showMainShell(); });
    connect(m_workpiecePreviewPage, &WorkpiecePreviewPage::minimizeRequested,
            this, &QWidget::showMinimized);
    connect(m_workpiecePreviewPage, &WorkpiecePreviewPage::maximizeRequested,
            this, [this] {
        isMaximized() ? showNormal() : showMaximized();
    });
    connect(m_windowChrome, &WindowChromeController::maximizedChanged,
            m_workpiecePreviewPage, &WorkpiecePreviewPage::setWindowMaximized);
    m_workpiecePreviewPage->setWindowMaximized(isMaximized());
    connect(m_workpiecePreviewPage, &WorkpiecePreviewPage::closeRequested,
            this, &QWidget::close);
    connect(m_workpiecePreviewPage, &WorkpiecePreviewPage::dragRequested,
            this, [this] {
        if (windowHandle()) windowHandle()->startSystemMove();
    });
}

void MainWindow::presentWorkpiecePreview(const QString &path)
{
    const OperationResult result = openWorkpiecePreview(path);
    if (!result) showVisibleError(result.message);
}

OperationResult MainWindow::openWorkpiecePreview(const QString &path)
{
    if (!m_workpiecePreviewPage) {
        return OperationResult::failure(ErrorCode::NotRegistered,
                                        QStringLiteral("持久工件预览页未接入"));
    }
    const OperationResult presented = m_workpiecePreviewPage->presentWorkpiece(path);
    if (!presented) return presented;
    return showWorkpiecePreview();
}

void MainWindow::connectNavigation()
{
    connect(ui->mainToolbarFrame, &MainToolBar::pageRequested,
            this, [this](const QString &pageKey) { showPageKey(pageKey); });
    connect(ui->mainToolbarFrame, &MainToolBar::globalParamsMenuRequested, this, [this] {
        ui->globalParamsOverlay->toggleAt(ui->mainToolbarFrame,
                                          ui->mainToolbarFrame->globalParamsAction());
    });
    connect(ui->globalParamsOverlay, &GlobalParamsMenu::pageRequested,
            this, [this](const QString &pageKey) { showPageKey(pageKey); });
}

void MainWindow::handlePageActivated(const QString &pageKey, PageId id, QWidget *host)
{
    if (id == PageId::GlobalParams) {
        if (auto *page = qobject_cast<GlobalParamsPage *>(m_registry->instance(id))) {
            const OperationResult categoryResult = page->setPageKey(pageKey);
            if (!categoryResult) {
                showVisibleError(categoryResult.message);
                return;
            }
        }
    }

    ui->pageRouterStack->setCurrentWidget(host);
    ui->rootPageStack->setCurrentWidget(ui->mainShellPage);
    ui->mainToolbarFrame->setCurrentPageKey(pageKey);
    ui->globalParamsOverlay->setCurrentPageKey(pageKey);
    m_context.log().append(LogLevel::Info,
                           QStringLiteral("页面激活：%1").arg(pageKey),
                           QStringLiteral("navigation"));
}

QWidget *MainWindow::hostFor(PageId id) const
{
    switch (id) {
    case PageId::TaskExecution: return ui->taskExecutionPageHost;
    case PageId::WorkpieceManager: return ui->workpieceManagerPageHost;
    case PageId::DeviceManagement: return ui->deviceManagementPageHost;
    case PageId::GlobalParams: return ui->globalParamsPageHost;
    case PageId::ProductionReport: return ui->productionReportPageHost;
    }
    return nullptr;
}

OperationResult MainWindow::showPage(PageId id)
{
    switch (id) {
    case PageId::TaskExecution: return showPageKey(QStringLiteral("task-exec"));
    case PageId::WorkpieceManager: return showPageKey(QStringLiteral("workpiece-mgr"));
    case PageId::DeviceManagement: return showPageKey(QStringLiteral("device-mgr"));
    case PageId::GlobalParams: return showPageKey(QStringLiteral("global-params-welding"));
    case PageId::ProductionReport: return showPageKey(QStringLiteral("report"));
    }
    return showPageKey(QStringLiteral("unknown"));
}

OperationResult MainWindow::showPageKey(const QString &pageKey)
{
    if (!NavigationController::isKnownPageKey(pageKey)) {
        return m_navigation->navigate(pageKey);
    }

    const bool restorePreviewOnFailure = m_previewActive;
    if (m_previewActive) {
        deactivatePreviewLifecycle();
        m_previewActive = false;
    }

    const OperationResult result = m_navigation->navigate(pageKey);
    if (!result && restorePreviewOnFailure) {
        const OperationResult previewResult = activatePreviewLifecycle();
        if (previewResult) {
            m_previewActive = true;
            ui->rootPageStack->setCurrentWidget(ui->workpiecePreviewPageHost);
        }
    }
    return result;
}

QString MainWindow::currentPageKey() const
{
    return m_navigation ? m_navigation->currentPageKey() : QString();
}

OperationResult MainWindow::setPersistentWorkpiecePreviewPage(QWidget *page)
{
    if (!page) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("工件预览页不能为空"));
    }
    if (m_previewPage) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("持久工件预览页已安装"));
    }
    page->setParent(ui->workpiecePreviewPageHost);
    ui->workpiecePreviewPageHost->layout()->addWidget(page);
    m_previewPage = page;
    return OperationResult::success();
}

OperationResult MainWindow::showWorkpiecePreview()
{
    if (!m_previewPage) {
        return OperationResult::failure(ErrorCode::NotRegistered,
                                        QStringLiteral("持久工件预览页未接入"));
    }
    if (m_previewActive) {
        return OperationResult::success();
    }

    m_navigation->deactivateCurrent();
    const OperationResult result = activatePreviewLifecycle();
    if (!result) {
        m_navigation->navigate(currentPageKey());
        return result;
    }
    ui->globalParamsOverlay->hide();
    ui->rootPageStack->setCurrentWidget(ui->workpiecePreviewPageHost);
    m_previewPage->show();
    m_previewActive = true;
    return OperationResult::success();
}

OperationResult MainWindow::showMainShell()
{
    if (!m_previewActive) {
        ui->rootPageStack->setCurrentWidget(ui->mainShellPage);
        return OperationResult::success();
    }
    const QString returnKey = currentPageKey().isEmpty()
        ? QStringLiteral("task-exec") : currentPageKey();
    return showPageKey(returnKey);
}

OperationResult MainWindow::activatePreviewLifecycle()
{
    if (auto *lifecycle = dynamic_cast<IPageLifecycle *>(m_previewPage)) {
        return lifecycle->onPageActivated();
    }
    return OperationResult::success();
}

void MainWindow::deactivatePreviewLifecycle()
{
    if (auto *lifecycle = dynamic_cast<IPageLifecycle *>(m_previewPage)) {
        lifecycle->onPageDeactivated();
    }
}

void MainWindow::showVisibleError(const QString &message)
{
    ui->developmentTitleLabel->setText(QStringLiteral("页面不可用"));
    ui->developmentMessageLabel->setText(message);
    ui->pageRouterStack->setCurrentWidget(ui->developmentPlaceholderPage);
    m_context.log().append(LogLevel::Error, message, QStringLiteral("navigation"));
}

void MainWindow::showAiAssistDialog()
{
    const bool wasVisible = m_aiAssistDialog && m_aiAssistDialog->isVisible();
    if (!m_aiAssistDialog) {
        m_aiAssistDialog = new AIAssistDialog(this);
    }
    m_aiAssistDialog->show();
    if (wasVisible) {
        m_aiAssistDialog->raise();
        m_aiAssistDialog->activateWindow();
    }
}

void MainWindow::closeEvent(QCloseEvent *event)
{
    if (!m_shutdownStarted) {
        m_shutdownStarted = true;
        ui->globalParamsOverlay->hide();
        if (m_previewActive) {
            deactivatePreviewLifecycle();
            m_previewActive = false;
        }
        if (m_workpiecePreviewPage) m_workpiecePreviewPage->shutdown();
        m_navigation->deactivateCurrent();
        m_context.shutdown();
    }
    QMainWindow::closeEvent(event);
}

} // namespace newvisi
