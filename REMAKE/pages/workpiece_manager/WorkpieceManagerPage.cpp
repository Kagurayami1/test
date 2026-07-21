#include "pages/workpiece_manager/WorkpieceManagerPage.h"

#include "pages/workpiece_manager/WorkpieceCatalogModel.h"
#include "pages/workpiece_manager/WorkpieceCategoryModel.h"
#include "pages/workpiece_manager/WorkpieceManagerController.h"
#include "dialogs/WorkpieceDeleteDialog.h"
#include "dialogs/WorkpieceRenameDialog.h"
#include "services/TaskExecutor.h"
#include "services/ThumbnailService.h"
#include "services/WorkpieceOperationsService.h"
#include "widgets/workpiece/WorkpieceDetailsSidebar.h"
#include "ui_WorkpieceManagerPage.h"

#include <QDialog>
#include <QFileDialog>
#include <QHeaderView>
#include <QItemSelectionModel>
#include <QMessageBox>
#include <QResizeEvent>
#include <QSignalBlocker>
#include <QStandardPaths>

namespace newvisi {
namespace {

QDir defaultCatalogRoot()
{
    const QString configured = qEnvironmentVariable("NEWVISI_WORKPIECE_ROOT").trimmed();
    if (!configured.isEmpty()) return QDir(configured);
    return QDir(QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation))
        .filePath(QStringLiteral("workpieces"));
}

QDir defaultThumbnailCacheRoot()
{
    return QDir(QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation))
        .filePath(QStringLiteral("workpiece-thumbnails"));
}

} // namespace

WorkpieceManagerPage::WorkpieceManagerPage(QWidget *parent)
    : QWidget(parent), ui(new Ui::WorkpieceManagerPage)
{
    ui->setupUi(this);
    auto *executor = new TaskExecutor(this);
    initialize(*executor, defaultCatalogRoot(), defaultThumbnailCacheRoot());
}

WorkpieceManagerPage::WorkpieceManagerPage(TaskExecutor &executor,
                                           const QDir &catalogRoot,
                                           QWidget *parent)
    : QWidget(parent), ui(new Ui::WorkpieceManagerPage)
{
    ui->setupUi(this);
    initialize(executor, catalogRoot,
               QDir(catalogRoot.absolutePath()).filePath(QStringLiteral(".thumbnails")));
}

WorkpieceManagerPage::WorkpieceManagerPage(TaskExecutor &executor,
                                           const QDir &catalogRoot,
                                           const QDir &thumbnailCacheRoot,
                                           QWidget *parent)
    : QWidget(parent), ui(new Ui::WorkpieceManagerPage)
{
    ui->setupUi(this);
    initialize(executor, catalogRoot, thumbnailCacheRoot);
}

WorkpieceManagerPage::WorkpieceManagerPage(TaskExecutor &executor,
                                           WorkpieceOperationsService &operations,
                                           ThumbnailService &thumbnailService,
                                           QWidget *parent)
    : QWidget(parent), ui(new Ui::WorkpieceManagerPage)
{
    ui->setupUi(this);
    initialize(executor, operations.catalogRoot(), operations.thumbnailCacheRoot(),
               &operations, &thumbnailService);
}

WorkpieceManagerPage::~WorkpieceManagerPage()
{
    if (m_controller) m_controller->deactivate();
    delete ui;
}

OperationResult WorkpieceManagerPage::onPageActivated()
{
    const OperationResult result = m_controller->activate();
    if (m_controller->hasLoadedCatalog()) requestVisibleThumbnails();
    return result;
}

void WorkpieceManagerPage::onPageDeactivated()
{
    m_thumbnailService->cancelAll();
    m_controller->deactivate();
}

OperationResult WorkpieceManagerPage::refreshCatalog(const QString &preferredSelectionPath)
{
    return m_controller->refreshCatalog(preferredSelectionPath);
}

WorkpieceManagerController &WorkpieceManagerPage::controller() noexcept
{
    return *m_controller;
}

WorkpieceCommandController &WorkpieceManagerPage::commandController() noexcept
{
    return *m_commandController;
}

ThumbnailService &WorkpieceManagerPage::thumbnailService() noexcept
{
    return *m_thumbnailService;
}

QString WorkpieceManagerPage::selectedPath() const
{
    return m_controller->selectedPath();
}

bool WorkpieceManagerPage::isScanning() const
{
    return m_controller->isScanning();
}

void WorkpieceManagerPage::resizeEvent(QResizeEvent *event)
{
    QWidget::resizeEvent(event);
    if (m_controller && m_controller->selectedEntry()) updateDetails();
}

void WorkpieceManagerPage::initialize(TaskExecutor &executor,
                                      const QDir &catalogRoot,
                                      const QDir &thumbnailCacheRoot,
                                      WorkpieceOperationsService *operations,
                                      ThumbnailService *thumbnailService)
{
    m_controller = new WorkpieceManagerController(executor, catalogRoot, this);
    m_commandController = operations
        ? operations
        : new WorkpieceCommandController(executor, catalogRoot, thumbnailCacheRoot, this);
    m_thumbnailService = thumbnailService
        ? thumbnailService : new ThumbnailService(executor, thumbnailCacheRoot, this);
    m_detailsSidebar = ui->workpieceDetailPanel;
    m_renameDialog = new WorkpieceRenameDialog(this);
    m_deleteDialog = new WorkpieceDeleteDialog(this);
    ui->workpieceGrid->setModel(&m_controller->filteredModel());
    ui->fileList->setModel(&m_controller->filteredModel());
    ui->categoryList->setModel(&m_controller->categoryModel());

    m_selectionModel = new QItemSelectionModel(&m_controller->filteredModel(), this);
    ui->workpieceGrid->setSelectionModel(m_selectionModel);
    ui->fileList->setSelectionModel(m_selectionModel);
    ui->fileList->setSelectionMode(QAbstractItemView::SingleSelection);
    ui->fileList->setSelectionBehavior(QAbstractItemView::SelectRows);
    ui->fileList->setUniformRowHeights(true);
    ui->categoryList->setSelectionMode(QAbstractItemView::SingleSelection);
    ui->categoryList->setSelectionBehavior(QAbstractItemView::SelectRows);
    ui->categoryList->header()->setSectionResizeMode(0, QHeaderView::Stretch);
    ui->categoryList->header()->setSectionResizeMode(1, QHeaderView::Fixed);
    ui->categoryList->header()->resizeSection(1, 38);

    ui->addCategoryButton->setEnabled(false);
    ui->addCategoryButton->setToolTip(QStringLiteral("新增分类不属于 W03，尚未接入"));
    ui->addWorkpieceButton->setToolTip(QStringLiteral("导入 STL / PCD 工件"));
    m_detailsSidebar->setLargePreviewToolTip(QStringLiteral("请求打开 W04 持久预览页"));
    ui->workpieceViewStack->setCurrentWidget(ui->defaultView);
    setDetailPanelVisible(false);
    updateDetails();
    updateCatalogPresentation();
    updateOperationActions();
    connectUi();
}

void WorkpieceManagerPage::connectUi()
{
    connect(ui->searchField, &QLineEdit::textChanged,
            m_controller, &WorkpieceManagerController::setSearchQuery);
    connect(ui->refreshWorkpieceButton, &QPushButton::clicked, this, [this] {
        if (m_controller->isScanning()) m_controller->cancelScan();
        else m_controller->refreshCatalog();
    });
    connect(ui->detailsWorkpieceButton, &QPushButton::clicked, this, [this] {
        if (!m_controller->selectedEntry()) return;
        m_detailPanelOpen = true;
        updateDetails();
    });
    connect(ui->addWorkpieceButton, &QPushButton::clicked,
            this, &WorkpieceManagerPage::importFromDialog);
    connect(ui->renameWorkpieceButton, &QPushButton::clicked,
            this, &WorkpieceManagerPage::openRenameDialog);
    connect(ui->deleteWorkpieceButton, &QPushButton::clicked,
            this, &WorkpieceManagerPage::openDeleteDialog);
    connect(m_detailsSidebar, &WorkpieceDetailsSidebar::renameRequested,
            this, &WorkpieceManagerPage::openRenameDialog);
    connect(m_detailsSidebar, &WorkpieceDetailsSidebar::deleteRequested,
            this, &WorkpieceManagerPage::openDeleteDialog);
    connect(m_detailsSidebar, &WorkpieceDetailsSidebar::closeRequested, this, [this] {
        m_detailPanelOpen = false;
        setDetailPanelVisible(false);
    });
    connect(m_detailsSidebar, &WorkpieceDetailsSidebar::largePreviewRequested,
            this, &WorkpieceManagerPage::requestSelectedPreview);
    connect(m_renameDialog, &QDialog::accepted, this, [this] {
        const std::optional<WorkpieceCatalogEntry> selected = m_controller->selectedEntry();
        if (selected) {
            const OperationResult result = m_commandController->renameWorkpiece(
                *selected, m_renameDialog->requestedName());
            if (!result) showOperationFailure(QStringLiteral("重命名"), result);
        }
    });
    connect(m_deleteDialog, &QDialog::accepted, this, [this] {
        const std::optional<WorkpieceCatalogEntry> selected = m_controller->selectedEntry();
        if (selected) {
            const OperationResult result = m_commandController->deleteWorkpiece(*selected);
            if (!result) showOperationFailure(QStringLiteral("删除"), result);
        }
    });
    connect(ui->categoryList->selectionModel(), &QItemSelectionModel::currentChanged,
            this, [this](const QModelIndex &current) {
        if (m_syncingCategorySelection || !current.isValid()) return;
        m_controller->setCategoryFilter(
            current.data(WorkpieceCategoryModel::NameRole).toString(),
            current.data(WorkpieceCategoryModel::ParentNameRole).toString(),
            current.data(WorkpieceCategoryModel::LevelRole).toInt());
    });
    connect(m_selectionModel, &QItemSelectionModel::currentChanged,
            this, [this](const QModelIndex &current) {
        m_controller->selectProxyRow(current.isValid() ? current.row() : -1);
    });
    const auto selectWorkpiece = [this](const QModelIndex &index) {
        if (!index.isValid()) return;
        m_controller->selectProxyRow(index.row());
    };
    connect(ui->workpieceGrid, &QListView::clicked, this, selectWorkpiece);
    connect(ui->fileList, &QTreeView::clicked, this, selectWorkpiece);
    connect(ui->workpieceGrid, &QListView::doubleClicked, this,
            [this, selectWorkpiece](const QModelIndex &index) {
        selectWorkpiece(index);
        requestSelectedPreview();
    });

    connect(m_controller, &WorkpieceManagerController::scanStateChanged,
            this, [this](bool scanning) {
        updateBusyPresentation(scanning);
        updateOperationActions();
    });
    connect(m_controller, &WorkpieceManagerController::catalogChanged,
            this, [this] {
        synchronizeCategorySelection();
        synchronizeSelection();
        updateCatalogPresentation();
        updateDetails();
        requestVisibleThumbnails();
        updateOperationActions();
    });
    connect(m_controller, &WorkpieceManagerController::filterChanged,
            this, [this] {
        synchronizeCategorySelection();
        synchronizeSelection();
        updateCatalogPresentation();
        requestVisibleThumbnails();
        updateOperationActions();
    });
    connect(m_controller, &WorkpieceManagerController::selectionChanged,
            this, [this] {
        if (m_controller->selectedPath().isEmpty()) m_detailPanelOpen = false;
        synchronizeSelection();
        updateDetails();
        if (const std::optional<WorkpieceCatalogEntry> selected = m_controller->selectedEntry()) {
            requestThumbnail(*selected);
        }
        updateOperationActions();
    });
    connect(m_controller, &WorkpieceManagerController::errorOccurred,
            this, [this](const QString &message) {
        if (m_controller->totalCount() == 0) {
            ui->workpieceEmptyLabel->setText(QStringLiteral("目录扫描失败\n%1").arg(message));
            ui->workpieceGridStack->setCurrentWidget(ui->workpieceEmptyPage);
        }
        ui->refreshWorkpieceButton->setToolTip(message);
    });

    connect(m_commandController, &WorkpieceCommandController::operationStateChanged,
            this, [this](bool) { updateOperationActions(); });
    connect(m_commandController, &WorkpieceCommandController::catalogRefreshRequested,
            this, [this](const QString &preferredPath) {
        m_thumbnailService->cancelAll();
        m_controller->refreshCatalog(preferredPath);
    });
    connect(m_commandController, &WorkpieceCommandController::operationFinished,
            this, [this](const QString &operation, const OperationResult &result) {
        if (!result && result.code != ErrorCode::Cancelled) {
            showOperationFailure(operation, result);
        } else if (result) {
            ui->refreshWorkpieceButton->setToolTip(result.message);
        }
    });
    connect(m_thumbnailService, &ThumbnailService::thumbnailReady,
            this, [this](const QString &path, const QImage &image, quint64) {
        m_controller->catalogModel().setThumbnail(path, image);
        if (m_controller->selectedPath().compare(path, Qt::CaseInsensitive) == 0) {
            updateDetails();
        }
    });
    connect(m_thumbnailService, &ThumbnailService::thumbnailFailed,
            this, [this](const QString &path, const OperationResult &, quint64) {
        m_controller->catalogModel().setThumbnailFailed(path);
        if (m_controller->selectedPath().compare(path, Qt::CaseInsensitive) == 0) {
            updateDetails();
        }
    });
}

void WorkpieceManagerPage::synchronizeSelection()
{
    const int row = m_controller->selectedProxyRow();
    const QModelIndex index = m_controller->filteredModel().index(row, 0);
    const QSignalBlocker blocker(m_selectionModel);
    if (!index.isValid()) {
        m_selectionModel->clear();
        return;
    }
    m_selectionModel->setCurrentIndex(
        index, QItemSelectionModel::ClearAndSelect | QItemSelectionModel::Rows);
    ui->workpieceGrid->scrollTo(index, QAbstractItemView::EnsureVisible);
    ui->fileList->scrollTo(index, QAbstractItemView::EnsureVisible);
}

void WorkpieceManagerPage::synchronizeCategorySelection()
{
    const WorkpieceFilterModel &filter = m_controller->filteredModel();
    const QModelIndex index = m_controller->categoryModel().indexForFilter(
        filter.categoryName(), filter.categoryParent(), filter.categoryLevel());
    if (!index.isValid()) return;
    m_syncingCategorySelection = true;
    ui->categoryList->setCurrentIndex(index);
    if (index.parent().isValid()) ui->categoryList->expand(index.parent());
    m_syncingCategorySelection = false;
}

void WorkpieceManagerPage::updateCatalogPresentation()
{
    ui->currentCategoryTitleLabel->setText(m_controller->currentCategoryTitle());
    ui->workpieceCountLabel->setText(
        QStringLiteral("共 %1 / %2 个工件")
            .arg(m_controller->visibleCount()).arg(m_controller->totalCount()));
    if (m_controller->visibleCount() > 0) {
        ui->workpieceGridStack->setCurrentWidget(ui->workpieceCardsPage);
    } else {
        if (!m_controller->isScanning()) {
            ui->workpieceEmptyLabel->setText(QStringLiteral(
                "暂无工件\n请点击“新增”导入工件模型或刷新目录"));
        }
        ui->workpieceGridStack->setCurrentWidget(ui->workpieceEmptyPage);
    }
}

void WorkpieceManagerPage::updateDetails()
{
    const std::optional<WorkpieceCatalogEntry> selected = m_controller->selectedEntry();
    WorkpieceDetailsState state;
    state.entry = selected;
    state.busy = m_commandController->isBusy() || m_controller->isScanning();
    if (!selected) {
        m_detailPanelOpen = false;
        m_detailsSidebar->setState(state);
        setDetailPanelVisible(false);
        return;
    }

    state.thumbnail = m_controller->catalogModel().thumbnailForPath(selected->filePath);
    state.thumbnailState = m_controller->catalogModel().thumbnailStateForPath(selected->filePath);
    m_detailsSidebar->setState(state);
    setDetailPanelVisible(m_detailPanelOpen);
}

void WorkpieceManagerPage::setDetailPanelVisible(bool visible)
{
    m_detailsSidebar->setVisible(visible);
}

void WorkpieceManagerPage::updateBusyPresentation(bool scanning)
{
    ui->refreshWorkpieceButton->setText(scanning ? QStringLiteral("取消扫描")
                                                 : QStringLiteral("刷新"));
    ui->refreshWorkpieceButton->setToolTip(
        scanning ? QStringLiteral("取消当前目录扫描") : QString());
    if (scanning && m_controller->totalCount() == 0) {
        ui->workpieceEmptyLabel->setText(QStringLiteral("正在扫描工件目录…"));
        ui->workpieceGridStack->setCurrentWidget(ui->workpieceEmptyPage);
    } else if (!scanning) {
        updateCatalogPresentation();
    }
}

void WorkpieceManagerPage::updateOperationActions()
{
    const bool busy = m_commandController->isBusy() || m_controller->isScanning();
    const bool hasSelection = m_controller->selectedEntry().has_value();
    ui->detailsWorkpieceButton->setEnabled(!busy && hasSelection);
    ui->addWorkpieceButton->setEnabled(!busy);
    ui->renameWorkpieceButton->setEnabled(!busy && hasSelection);
    ui->deleteWorkpieceButton->setEnabled(!busy && hasSelection);
    updateDetails();
}

void WorkpieceManagerPage::requestVisibleThumbnails()
{
    for (int row = 0; row < m_controller->filteredModel().rowCount(); ++row) {
        const QModelIndex proxy = m_controller->filteredModel().index(row, 0);
        const QModelIndex source = m_controller->filteredModel().mapToSource(proxy);
        const WorkpieceCatalogEntry *entry = m_controller->catalogModel().entryAt(source.row());
        if (entry) requestThumbnail(*entry);
    }
}

void WorkpieceManagerPage::requestThumbnail(const WorkpieceCatalogEntry &entry)
{
    if (entry.kind != WorkpieceKind::Stl) return;
    const QString state = m_controller->catalogModel().thumbnailStateForPath(entry.filePath);
    if (state == QStringLiteral("loading") || state == QStringLiteral("ready")
        || state == QStringLiteral("failed")) {
        return;
    }
    m_controller->catalogModel().setThumbnailLoading(entry.filePath);
    if (m_thumbnailService->requestThumbnail(entry) == 0) {
        m_controller->catalogModel().setThumbnailFailed(entry.filePath);
    }
}

void WorkpieceManagerPage::importFromDialog()
{
    const QString sourcePath = QFileDialog::getOpenFileName(
        this, QStringLiteral("导入工件"),
        QStandardPaths::writableLocation(QStandardPaths::DocumentsLocation),
        QStringLiteral("工件文件 (*.stl *.pcd);;STL 模型 (*.stl);;PCD 点云 (*.pcd)"));
    if (sourcePath.isEmpty()) return;

    const WorkpieceFilterModel &filter = m_controller->filteredModel();
    QString category;
    QString subcategory;
    if (filter.categoryLevel() == 0) {
        category = filter.categoryName();
    } else if (filter.categoryLevel() == 1) {
        category = filter.categoryParent();
        subcategory = filter.categoryName();
    }
    const OperationResult result = m_commandController->importWorkpiece(
        sourcePath, category, subcategory);
    if (!result) showOperationFailure(QStringLiteral("导入"), result);
}

void WorkpieceManagerPage::openRenameDialog()
{
    const std::optional<WorkpieceCatalogEntry> selected = m_controller->selectedEntry();
    if (!selected) return;
    m_renameDialog->setCurrentName(selected->name);
    m_renameDialog->open();
    if (auto *field = m_renameDialog->findChild<QLineEdit *>(QStringLiteral("renameField"))) {
        field->selectAll();
        field->setFocus();
    }
}

void WorkpieceManagerPage::openDeleteDialog()
{
    const std::optional<WorkpieceCatalogEntry> selected = m_controller->selectedEntry();
    if (!selected) return;
    m_deleteDialog->setWorkpieceName(selected->name);
    m_deleteDialog->open();
}

void WorkpieceManagerPage::showOperationFailure(const QString &operation,
                                                const OperationResult &result)
{
    QMessageBox::warning(this,
                         QStringLiteral("工件%1失败").arg(operation),
                         result.message.isEmpty() ? QStringLiteral("操作未完成") : result.message);
}

void WorkpieceManagerPage::requestSelectedPreview()
{
    const std::optional<WorkpieceCatalogEntry> selected = m_controller->selectedEntry();
    if (selected) emit previewRequested(selected->filePath);
}

} // namespace newvisi
