#include "pages/workpiece_preview/WorkpiecePreviewPage.h"

#include "models/AppStatusModel.h"
#include "pages/workpiece_preview/WorkpiecePreviewController.h"
#include "pages/workpiece_preview/WorkpiecePreviewSidebarPresenter.h"
#include "pages/workpiece_preview/WorkpieceViewportPresenter.h"
#include "pages/workpiece_preview/rendering/GeometryViewport.h"
#include "services/AppLogService.h"
#include "services/TaskExecutor.h"
#include "services/ThumbnailService.h"
#include "services/WorkpieceOperationsService.h"
#include "widgets/workpiece/WorkpieceDetailsSidebar.h"
#include "ui_WorkpiecePreviewPage.h"

#include <QComboBox>
#include <QDir>
#include <QEvent>
#include <QFileInfo>
#include <QGridLayout>
#include <QIcon>
#include <QKeySequence>
#include <QKeyEvent>
#include <QMouseEvent>
#include <QPixmap>
#include <QPushButton>
#include <QResizeEvent>
#include <QShortcut>
#include <QStandardPaths>
#include <QToolButton>

namespace newvisi {
namespace {

QString sizeLabel(qint64 bytes)
{
    if (bytes >= 1024LL * 1024LL) {
        return QStringLiteral("%1 MB").arg(bytes / (1024.0 * 1024.0), 0, 'f', 1);
    }
    if (bytes >= 1024LL) {
        return QStringLiteral("%1 KB").arg(bytes / 1024.0, 0, 'f', 1);
    }
    return QStringLiteral("%1 B").arg(bytes);
}

QDir defaultCatalogRoot()
{
    const QString configured = qEnvironmentVariable("NEWVISI_WORKPIECE_ROOT").trimmed();
    if (!configured.isEmpty()) return QDir(configured);
    return QDir(QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation))
        .filePath(QStringLiteral("workpieces"));
}

QDir defaultThumbnailCacheRoot()
{
    const QString configured = qEnvironmentVariable(
        "NEWVISI_WORKPIECE_THUMBNAIL_ROOT").trimmed();
    if (!configured.isEmpty()) return QDir(configured);
    return QDir(QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation))
        .filePath(QStringLiteral("workpiece-thumbnails"));
}

} // namespace

WorkpiecePreviewPage::WorkpiecePreviewPage(TaskExecutor &executor,
                                           AppStatusModel &status,
                                           AppLogService &log,
                                           QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::WorkpiecePreviewPage)
    , m_log(log)
    , m_controller(nullptr)
{
    ui->setupUi(this);
    m_operations = new WorkpieceOperationsService(
        executor, defaultCatalogRoot(), defaultThumbnailCacheRoot(), this);
    m_thumbnailService = new ThumbnailService(
        executor, defaultThumbnailCacheRoot(), this);
    finishInitialization(executor, status, *m_operations, *m_thumbnailService);
}

WorkpiecePreviewPage::WorkpiecePreviewPage(
    TaskExecutor &executor,
    AppStatusModel &status,
    AppLogService &log,
    WorkpieceOperationsService &operations,
    ThumbnailService &thumbnailService,
    QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::WorkpiecePreviewPage)
    , m_log(log)
    , m_controller(nullptr)
    , m_operations(&operations)
    , m_thumbnailService(&thumbnailService)
{
    ui->setupUi(this);
    finishInitialization(executor, status, operations, thumbnailService);
}

void WorkpiecePreviewPage::finishInitialization(
    TaskExecutor &executor,
    AppStatusModel &status,
    WorkpieceOperationsService &operations,
    ThumbnailService &thumbnailService)
{
    ui->previewTitleLayout->setColumnStretch(0, 1);
    ui->previewTitleLayout->setColumnStretch(1, 0);
    ui->previewTitleLayout->setColumnStretch(2, 1);
    ui->previewSidecarLayout->setStretch(1, 1);
    ui->previewTitleLayout->removeWidget(ui->previewAppName);
    ui->previewAppName->setAttribute(Qt::WA_TransparentForMouseEvents);
    ui->previewAppName->raise();
    const QPixmap logo(QStringLiteral(":/resources/icons/logo_app.png"));
    ui->previewLogoLabel->setPixmap(logo.scaledToHeight(18, Qt::SmoothTransformation));
    m_controller = new WorkpiecePreviewController(executor, *ui->geometryViewport, this);
    m_viewportPresenter = new WorkpieceViewportPresenter(
        *ui->geometryViewport, this);
    m_sidebarPresenter = new WorkpiecePreviewSidebarPresenter(
        *ui->geometryViewport, *m_controller, *ui->workpieceDetailPanel,
        operations, thumbnailService, operations.catalogRoot(), this);
    connectUi(status);

    auto *escape = new QShortcut(QKeySequence(Qt::Key_Escape), this);
    escape->setContext(Qt::WidgetWithChildrenShortcut);
    connect(escape, &QShortcut::activated, this, &WorkpiecePreviewPage::backRequested);
    updateWeldPresentation();
    connect(m_sidebarPresenter,
            &WorkpiecePreviewSidebarPresenter::backToManagerRequested,
            this, &WorkpiecePreviewPage::backRequested);
    connect(m_sidebarPresenter,
            &WorkpiecePreviewSidebarPresenter::operationResult,
            this, [this](const OperationResult &result) {
        if (!result.message.isEmpty()) {
            ui->previewStatusText->setText(result.message);
        }
    });
    setWindowMaximized(false);
    positionCenteredTitle();
}

WorkpiecePreviewPage::~WorkpiecePreviewPage()
{
    shutdown();
    delete m_sidebarPresenter;
    m_sidebarPresenter = nullptr;
    delete m_viewportPresenter;
    m_viewportPresenter = nullptr;
    delete ui;
}

void WorkpiecePreviewPage::connectUi(AppStatusModel &status)
{
    ui->previewTimeLabel->setText(status.currentTimeText());
    ui->previewStatusMeta->setText(
        QStringLiteral("运行中 | 版本号: %1").arg(status.versionText()));
    connect(&status, &AppStatusModel::clockChanged, this, [&status, this] {
        ui->previewTimeLabel->setText(status.currentTimeText());
    });
    connect(ui->previewBackButton, &QPushButton::clicked,
            this, &WorkpiecePreviewPage::backRequested);
    connect(ui->previewMinimizeButton, &QToolButton::clicked,
            this, &WorkpiecePreviewPage::minimizeRequested);
    connect(ui->previewMaximizeButton, &QToolButton::clicked,
            this, &WorkpiecePreviewPage::maximizeRequested);
    connect(ui->previewCloseAppButton, &QToolButton::clicked,
            this, &WorkpiecePreviewPage::closeRequested);
    ui->previewWindowTitleBar->installEventFilter(this);
    ui->geometryViewport->installEventFilter(this);

    connect(m_controller, &WorkpiecePreviewController::loadStarted,
            this, [this](const QString &path) {
        updateWorkpieceMetadata(path);
        ui->previewStatusText->setText(
            QStringLiteral("正在加载工件：%1").arg(QFileInfo(path).completeBaseName()));
        updateWeldPresentation();
    });
    connect(m_controller, &WorkpiecePreviewController::loadCompleted,
            this, &WorkpiecePreviewPage::handleLoadCompleted);
    connect(m_controller, &WorkpiecePreviewController::weldPresentationChanged,
            this, &WorkpiecePreviewPage::updateWeldPresentation);
    connect(ui->geometryViewport, &GeometryViewport::faceSelectionChanged,
            this, [this](int, int selectedCellCount, const QString &message) {
        ui->previewStatusText->setText(message);
        m_log.append(selectedCellCount > 0 ? LogLevel::Info : LogLevel::Warning,
                     message, QStringLiteral("workpiece-preview"));
    });

    connect(ui->previewHighlightButton, &QPushButton::clicked, this, [this] {
        showActionResult(m_controller->highlight(ui->previewWeldCombo->currentIndex()));
    });
    connect(ui->previewNextButton, &QPushButton::clicked, this, [this] {
        const OperationResult result = m_controller->highlightNext();
        if (result && m_controller->currentWeldIndex() >= 0) {
            ui->previewWeldCombo->setCurrentIndex(m_controller->currentWeldIndex());
        }
        showActionResult(result);
    });
    connect(ui->previewShowAllButton, &QPushButton::clicked, this, [this] {
        showActionResult(m_controller->showAll());
    });
    connect(ui->previewHideButton, &QPushButton::clicked, this, [this] {
        showActionResult(m_controller->hideWelds());
    });
}

OperationResult WorkpiecePreviewPage::presentWorkpiece(const QString &path)
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("工件预览页已关闭"));
    }
    return m_controller->loadWorkpiece(path);
}

OperationResult WorkpiecePreviewPage::onPageActivated()
{
    if (m_shutdown) {
        return OperationResult::failure(ErrorCode::Cancelled,
                                        QStringLiteral("工件预览页已关闭"));
    }
    ++m_activationCount;
    m_sidebarPresenter->setActive(true);
    m_viewportPresenter->setActive(true);
    ui->geometryViewport->setRenderingEnabled(true);
    ui->geometryViewport->requestRender();
    ui->geometryViewport->setFocus(Qt::OtherFocusReason);
    return OperationResult::success();
}

void WorkpiecePreviewPage::onPageDeactivated()
{
    if (m_shutdown) return;
    ++m_deactivationCount;
    m_sidebarPresenter->setActive(false);
    m_viewportPresenter->setActive(false);
    m_controller->cancelPendingLoad();
    ui->geometryViewport->clearFaceSelection();
    ui->geometryViewport->setRenderingEnabled(false);
}

void WorkpiecePreviewPage::shutdown()
{
    if (m_shutdown) return;
    m_shutdown = true;
    m_controller->shutdown();
    if (m_sidebarPresenter) m_sidebarPresenter->shutdown();
    if (m_viewportPresenter) m_viewportPresenter->shutdown();
    ui->geometryViewport->shutdown();
}

WorkpiecePreviewController &WorkpiecePreviewPage::controller() noexcept
{
    return *m_controller;
}

GeometryViewport &WorkpiecePreviewPage::viewport() noexcept
{
    return *ui->geometryViewport;
}

WorkpieceViewportPresenter &WorkpiecePreviewPage::viewportPresenter() noexcept
{
    return *m_viewportPresenter;
}

void WorkpiecePreviewPage::setWindowMaximized(bool maximized)
{
    ui->previewMaximizeButton->setText({});
    ui->previewMaximizeButton->setIcon(QIcon(maximized
        ? QStringLiteral(":/resources/icons/window_restore.svg")
        : QStringLiteral(":/resources/icons/window_maximize.svg")));
    ui->previewMaximizeButton->setIconSize(QSize(12, 12));
    ui->previewMaximizeButton->setToolTip(maximized ? QStringLiteral("还原")
                                                    : QStringLiteral("最大化"));
}

bool WorkpiecePreviewPage::eventFilter(QObject *watched, QEvent *event)
{
    if (watched == ui->geometryViewport && event->type() == QEvent::KeyPress) {
        auto *key = static_cast<QKeyEvent *>(event);
        if (key->key() == Qt::Key_Escape) {
            emit backRequested();
            key->accept();
            return true;
        }
    }
    if (watched == ui->previewWindowTitleBar) {
        if (event->type() == QEvent::MouseButtonPress) {
            auto *mouse = static_cast<QMouseEvent *>(event);
            if (mouse->button() == Qt::LeftButton) emit dragRequested();
        } else if (event->type() == QEvent::MouseButtonDblClick) {
            auto *mouse = static_cast<QMouseEvent *>(event);
            if (mouse->button() == Qt::LeftButton) {
                emit maximizeRequested();
                return true;
            }
        }
    }
    return QWidget::eventFilter(watched, event);
}

void WorkpiecePreviewPage::resizeEvent(QResizeEvent *event)
{
    QWidget::resizeEvent(event);
    positionCenteredTitle();
}

void WorkpiecePreviewPage::positionCenteredTitle()
{
    const int titleWidth = ui->previewAppName->sizeHint().width();
    ui->previewAppName->setGeometry(
        (ui->previewWindowTitleBar->width() - titleWidth) / 2,
        0, titleWidth, ui->previewWindowTitleBar->height());
}

void WorkpiecePreviewPage::updateWorkpieceMetadata(const QString &path)
{
    const QFileInfo info(path);
    ui->previewWorkpieceTitle->setText(info.completeBaseName());
    const QString category = info.dir().dirName().isEmpty()
        ? QStringLiteral("未分类") : info.dir().dirName();
    ui->previewWorkpieceMeta->setText(
        QStringLiteral("%1 - %2 - %3 - %4")
            .arg(info.suffix().toUpper(), category, sizeLabel(info.size()),
                 info.lastModified().toString(QStringLiteral("yyyy-MM-dd HH:mm"))));
    ui->previewSidecarValue->setText(QFileInfo(m_controller->sidecarPath()).fileName());
}

void WorkpiecePreviewPage::updateWeldPresentation()
{
    const int previous = ui->previewWeldCombo->currentIndex();
    ui->previewWeldCombo->clear();
    for (const WeldSeam &seam : m_controller->welds()) {
        const QString label = seam.label.isEmpty() ? seam.id : seam.label;
        ui->previewWeldCombo->addItem(label, seam.id);
    }
    const bool enabled = !m_controller->isLoading() && !m_controller->welds().isEmpty();
    ui->previewWeldCombo->setEnabled(enabled);
    ui->previewHighlightButton->setEnabled(enabled);
    ui->previewNextButton->setEnabled(enabled);
    ui->previewShowAllButton->setEnabled(enabled);
    ui->previewHideButton->setEnabled(enabled);
    if (enabled) {
        const int current = m_controller->currentWeldIndex() >= 0
            ? m_controller->currentWeldIndex()
            : qBound(0, previous, ui->previewWeldCombo->count() - 1);
        ui->previewWeldCombo->setCurrentIndex(current);
    }
}

void WorkpiecePreviewPage::showActionResult(const OperationResult &result)
{
    ui->previewStatusText->setText(result.message);
    m_log.append(result ? LogLevel::Info : LogLevel::Warning,
                 result.message, QStringLiteral("workpiece-preview"));
}

void WorkpiecePreviewPage::handleLoadCompleted(const OperationResult &result)
{
    updateWeldPresentation();
    ui->previewSidecarValue->setText(QFileInfo(m_controller->sidecarPath()).fileName());
    showActionResult(result);
}

} // namespace newvisi
