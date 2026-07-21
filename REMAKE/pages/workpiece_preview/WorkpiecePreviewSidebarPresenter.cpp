#include "pages/workpiece_preview/WorkpiecePreviewSidebarPresenter.h"

#include "dialogs/WorkpieceDeleteDialog.h"
#include "dialogs/WorkpieceRenameDialog.h"
#include "pages/workpiece_preview/WorkpiecePreviewController.h"
#include "pages/workpiece_preview/rendering/GeometryViewport.h"
#include "services/ThumbnailService.h"
#include "services/WorkpieceDataService.h"
#include "services/WorkpieceOperationsService.h"
#include "widgets/workpiece/WorkpieceDetailsSidebar.h"

#include <QAction>
#include <QFileInfo>
#include <QLineEdit>
#include <QMenu>
#include <QMessageBox>
#include <QSignalBlocker>

namespace newvisi {

WorkpiecePreviewSidebarPresenter::WorkpiecePreviewSidebarPresenter(
    GeometryViewport &viewport,
    WorkpiecePreviewController &previewController,
    WorkpieceDetailsSidebar &sidebar,
    WorkpieceOperationsService &operations,
    ThumbnailService &thumbnailService,
    QDir catalogRoot,
    QObject *parent)
    : QObject(parent)
    , m_viewport(viewport)
    , m_previewController(previewController)
    , m_sidebar(sidebar)
    , m_operations(operations)
    , m_thumbnailService(thumbnailService)
    , m_catalogRoot(catalogRoot.absolutePath())
{
    // The menu is a page-owned composition object; the viewport is only its
    // popup anchor and never knows its actions or business fields.
    m_contextMenu = new QMenu(&m_viewport);
    m_contextMenu->setObjectName(QStringLiteral("geometryViewportContextMenu"));
    m_displayMenu = m_contextMenu->addMenu(QStringLiteral("显示选项"));
    m_displayMenu->setObjectName(QStringLiteral("geometryDisplaySubmenu"));

    m_trackballAction = m_displayMenu->addAction(QStringLiteral("工件姿态轨迹球"));
    m_trackballAction->setObjectName(QStringLiteral("geometryTrackballVisibilityAction"));
    m_trackballAction->setCheckable(true);
    connect(m_trackballAction, &QAction::toggled,
            &m_viewport, &GeometryViewport::setTrackballVisible);

    m_wireframeAction = m_displayMenu->addAction(QStringLiteral("线框模式"));
    m_wireframeAction->setObjectName(QStringLiteral("geometryWireframeModeAction"));
    m_wireframeAction->setCheckable(true);
    connect(m_wireframeAction, &QAction::toggled,
            &m_viewport, &GeometryViewport::setWireframeMode);

    m_faceSelectionAction = m_displayMenu->addAction(QStringLiteral("选面功能"));
    m_faceSelectionAction->setObjectName(QStringLiteral("geometryFaceSelectionAction"));
    m_faceSelectionAction->setCheckable(true);
    m_faceSelectionAction->setChecked(true);
    connect(m_faceSelectionAction, &QAction::toggled,
            &m_viewport, &GeometryViewport::setFaceSelectionEnabled);

    m_detailsAction = m_displayMenu->addAction(QStringLiteral("工件详情侧栏"));
    m_detailsAction->setObjectName(QStringLiteral("workpieceDetailsSidebarAction"));
    m_detailsAction->setCheckable(true);
    connect(m_detailsAction, &QAction::toggled,
            this, &WorkpiecePreviewSidebarPresenter::setSidebarVisible);

    connect(m_contextMenu, &QMenu::aboutToShow,
            this, &WorkpiecePreviewSidebarPresenter::syncMenuState);
    connect(&m_viewport, &GeometryViewport::contextMenuRequested,
            this, [this](const QPoint &position) {
        if (m_active) {
            syncMenuState();
            m_contextMenu->popup(position);
        }
    });
    connect(&m_sidebar, &WorkpieceDetailsSidebar::closeRequested,
            this, [this] { setSidebarVisible(false); });
    connect(&m_sidebar, &WorkpieceDetailsSidebar::renameRequested,
            this, &WorkpiecePreviewSidebarPresenter::openRenameDialog);
    connect(&m_sidebar, &WorkpieceDetailsSidebar::deleteRequested,
            this, &WorkpiecePreviewSidebarPresenter::openDeleteDialog);

    m_renameDialog = new WorkpieceRenameDialog(&m_sidebar);
    m_deleteDialog = new WorkpieceDeleteDialog(&m_sidebar);
    connect(m_renameDialog, &QDialog::accepted, this, [this] {
        if (!m_entry) return;
        const OperationResult result = m_operations.renameWorkpiece(
            *m_entry, m_renameDialog->requestedName());
        if (!result) showOperationFailure(QStringLiteral("重命名"), result);
    });
    connect(m_deleteDialog, &QDialog::accepted, this, [this] {
        if (!m_entry) return;
        m_pendingOperationPath = m_currentPath;
        const OperationResult result = m_operations.deleteWorkpiece(*m_entry);
        if (!result) showOperationFailure(QStringLiteral("删除"), result);
    });

    connect(&m_previewController, &WorkpiecePreviewController::loadStarted,
            this, &WorkpiecePreviewSidebarPresenter::setCurrentPath);
    connect(&m_previewController, &WorkpiecePreviewController::loadCompleted,
            this, [this](const OperationResult &) {
        if (m_shutdown) return;
        refreshEntry();
        requestThumbnail();
        applyState();
    });
    connect(&m_operations, &WorkpieceOperationsService::operationStateChanged,
            this, [this](bool) { applyState(); });
    connect(&m_operations, &WorkpieceOperationsService::catalogRefreshRequested,
            this, [this](const QString &preferredPath) {
        if (m_shutdown) return;
        if (preferredPath.isEmpty() || m_currentPath.isEmpty()) return;
        const QString oldPath = QDir::cleanPath(QFileInfo(m_currentPath).absoluteFilePath());
        const QString nextPath = QDir::cleanPath(QFileInfo(preferredPath).absoluteFilePath());
        if (oldPath.compare(nextPath, Qt::CaseInsensitive) == 0) return;
        if (m_pendingOperationPath.compare(oldPath, Qt::CaseInsensitive) == 0
            || !QFileInfo::exists(oldPath)) {
            m_currentPath = nextPath;
            m_previewController.adoptPresentedPath(nextPath);
            refreshEntry();
            requestThumbnail();
            applyState();
        }
    });
    connect(&m_operations, &WorkpieceOperationsService::operationFinished,
            this, &WorkpiecePreviewSidebarPresenter::handleOperationFinished);
    connect(&m_thumbnailService, &ThumbnailService::thumbnailReady,
            this, [this](const QString &path, const QImage &image, quint64) {
        if (m_shutdown) return;
        if (m_currentPath.compare(path, Qt::CaseInsensitive) != 0) return;
        m_thumbnail = image;
        m_thumbnailState = QStringLiteral("ready");
        applyState();
    });
    connect(&m_thumbnailService, &ThumbnailService::thumbnailFailed,
            this, [this](const QString &path, const OperationResult &, quint64) {
        if (m_shutdown) return;
        if (m_currentPath.compare(path, Qt::CaseInsensitive) != 0) return;
        m_thumbnail = {};
        m_thumbnailState = QStringLiteral("failed");
        applyState();
    });

    m_sidebar.setState({});
    m_sidebar.setVisible(false);
}

WorkpiecePreviewSidebarPresenter::~WorkpiecePreviewSidebarPresenter()
{
    shutdown();
    m_contextMenu->hide();
    delete m_contextMenu;
    m_contextMenu = nullptr;
}

void WorkpiecePreviewSidebarPresenter::setActive(bool active)
{
    if (m_shutdown) return;
    m_active = active;
    if (!active) {
        m_contextMenu->hide();
        setSidebarVisible(false);
    }
}

void WorkpiecePreviewSidebarPresenter::shutdown()
{
    if (m_shutdown) return;
    m_shutdown = true;
    m_active = false;
    if (m_contextMenu) m_contextMenu->hide();
    if (m_renameDialog) m_renameDialog->reject();
    if (m_deleteDialog) m_deleteDialog->reject();
    setSidebarVisible(false);
}

void WorkpiecePreviewSidebarPresenter::setSidebarVisible(bool visible)
{
    m_sidebarVisible = visible;
    m_sidebar.setVisible(visible);
    const QSignalBlocker blocker(m_detailsAction);
    m_detailsAction->setChecked(visible);
}

void WorkpiecePreviewSidebarPresenter::setCurrentPath(const QString &path)
{
    if (m_shutdown) return;
    m_currentPath = QFileInfo(path).absoluteFilePath();
    m_thumbnail = {};
    m_thumbnailState.clear();
    refreshEntry();
    requestThumbnail();
    applyState();
}

void WorkpiecePreviewSidebarPresenter::refreshEntry()
{
    if (m_shutdown) return;
    m_entry = WorkpieceDataService().inspectCatalogEntry(m_catalogRoot, m_currentPath);
    if (!m_entry) {
        m_thumbnail = {};
        m_thumbnailState.clear();
    }
}

void WorkpiecePreviewSidebarPresenter::requestThumbnail()
{
    if (m_shutdown) return;
    if (!m_entry || m_entry->kind != WorkpieceKind::Stl) return;
    m_thumbnailState = QStringLiteral("loading");
    if (m_thumbnailService.requestThumbnail(*m_entry) == 0) {
        m_thumbnailState = QStringLiteral("failed");
    }
}

void WorkpiecePreviewSidebarPresenter::applyState()
{
    if (m_shutdown) return;
    WorkpieceDetailsState state;
    state.entry = m_entry;
    state.thumbnail = m_thumbnail;
    state.thumbnailState = m_thumbnailState;
    state.busy = m_previewController.isLoading() || m_operations.isBusy()
        || m_thumbnailService.hasPendingRequest(m_currentPath);
    state.previewAlreadyOpen = true;
    m_sidebar.setState(state);
}

void WorkpiecePreviewSidebarPresenter::syncMenuState()
{
    if (m_shutdown) return;
    const QSignalBlocker trackballBlocker(m_trackballAction);
    const QSignalBlocker wireframeBlocker(m_wireframeAction);
    const QSignalBlocker selectionBlocker(m_faceSelectionAction);
    const QSignalBlocker detailsBlocker(m_detailsAction);
    m_trackballAction->setChecked(m_viewport.trackballVisible());
    m_wireframeAction->setChecked(m_viewport.wireframeMode());
    m_faceSelectionAction->setChecked(m_viewport.faceSelectionEnabled());
    m_detailsAction->setChecked(m_sidebarVisible);
    m_wireframeAction->setEnabled(m_viewport.sceneKind() == GeometryViewport::SceneKind::Mesh);
    m_faceSelectionAction->setEnabled(m_viewport.sceneKind() == GeometryViewport::SceneKind::Mesh);
}

void WorkpiecePreviewSidebarPresenter::openRenameDialog()
{
    if (m_shutdown) return;
    if (!m_entry || m_operations.isBusy()) return;
    m_renameDialog->setCurrentName(m_entry->name);
    m_renameDialog->open();
    if (auto *field = m_renameDialog->findChild<QLineEdit *>(QStringLiteral("renameField"))) {
        field->selectAll();
        field->setFocus();
    }
}

void WorkpiecePreviewSidebarPresenter::openDeleteDialog()
{
    if (m_shutdown) return;
    if (!m_entry || m_operations.isBusy()) return;
    m_deleteDialog->setWorkpieceName(m_entry->name);
    m_deleteDialog->open();
}

void WorkpiecePreviewSidebarPresenter::showOperationFailure(
    const QString &operation, const OperationResult &result)
{
    QMessageBox::warning(&m_sidebar,
                         QStringLiteral("工件%1失败").arg(operation),
                         result.message.isEmpty() ? QStringLiteral("操作未完成") : result.message);
    emit operationResult(result);
}

void WorkpiecePreviewSidebarPresenter::handleOperationFinished(
    const QString &operation, const OperationResult &result)
{
    if (m_shutdown) return;
    emit operationResult(result);
    if (!result) {
        if (result.code != ErrorCode::Cancelled) {
            showOperationFailure(operation, result);
        }
        return;
    }
    if (operation == QStringLiteral("删除")
        && m_pendingOperationPath.compare(m_currentPath, Qt::CaseInsensitive) == 0) {
        m_previewController.clearCurrentWorkpiece();
        m_currentPath.clear();
        m_entry.reset();
        m_thumbnail = {};
        m_thumbnailState.clear();
        applyState();
        setSidebarVisible(false);
        emit backToManagerRequested();
    }
}

} // namespace newvisi
