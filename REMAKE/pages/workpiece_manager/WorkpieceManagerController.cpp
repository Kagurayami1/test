#include "pages/workpiece_manager/WorkpieceManagerController.h"

#include "services/TaskExecutor.h"
#include "services/WorkpieceDataService.h"

#include <QFileInfo>
#include <QTimer>

namespace newvisi {

WorkpieceManagerController::WorkpieceManagerController(TaskExecutor &executor,
                                                       QDir catalogRoot,
                                                       QObject *parent)
    : QObject(parent)
    , m_executor(executor)
    , m_catalogRoot(std::move(catalogRoot))
    , m_catalogModel(this)
    , m_categoryModel(this)
    , m_filteredModel(this)
{
    m_catalogRoot = QDir(m_catalogRoot.absolutePath());
    m_filteredModel.setSourceModel(&m_catalogModel);
}

WorkpieceManagerController::~WorkpieceManagerController()
{
    cancelScan();
}

OperationResult WorkpieceManagerController::activate()
{
    m_active = true;
    if (!m_loaded && !isScanning()) return refreshCatalog();
    return OperationResult::success();
}

void WorkpieceManagerController::deactivate()
{
    m_active = false;
    if (isScanning()) cancelScan();
}

OperationResult WorkpieceManagerController::refreshCatalog(const QString &preferredSelectionPath)
{
    if (!QDir().mkpath(m_catalogRoot.absolutePath())) {
        const QString message = QStringLiteral("无法创建工件目录：%1")
                                    .arg(m_catalogRoot.absolutePath());
        emit errorOccurred(message);
        return OperationResult::failure(ErrorCode::IoError, message);
    }

    if (m_scanHandle) m_scanHandle->cancel();
    auto pending = std::make_shared<PendingScan>();
    pending->preferredSelectionPath = preferredSelectionPath.isEmpty()
        ? m_selectedPath : normalizedPath(preferredSelectionPath);
    pending->generation = ++m_scanGeneration;
    const QDir root = m_catalogRoot;

    TaskHandle *handle = m_executor.submit(
        QStringLiteral("workpiece-catalog-scan"),
        [pending, root](const CancellationToken &token) {
            WorkpieceDataService service;
            return service.scanCatalog(root, pending->entries, token);
        });
    m_scanHandle = handle;
    emit scanStateChanged(true);

    connect(handle, &TaskHandle::finished, this,
            [this, handle, pending](const OperationResult &result) {
                completeScan(handle, pending, result);
            });
    if (handle->isFinished()) {
        const OperationResult result = handle->result();
        QTimer::singleShot(0, this, [this, handle, pending, result] {
            completeScan(handle, pending, result);
        });
    }
    return OperationResult::success(QStringLiteral("工件目录扫描已启动"),
                                    {{QStringLiteral("root"), m_catalogRoot.absolutePath()}});
}

void WorkpieceManagerController::cancelScan()
{
    if (m_scanHandle) m_scanHandle->cancel();
}

void WorkpieceManagerController::setSearchQuery(const QString &query)
{
    if (m_filteredModel.searchQuery() == query.trimmed()) return;
    m_filteredModel.setSearchQuery(query);
    ensureVisibleSelection();
    emit filterChanged();
    emit catalogChanged();
}

void WorkpieceManagerController::setCategoryFilter(const QString &name,
                                                   const QString &parentName,
                                                   int level)
{
    m_filteredModel.setCategoryFilter(name, parentName, level);
    ensureVisibleSelection();
    emit filterChanged();
    emit catalogChanged();
}

void WorkpieceManagerController::selectProxyRow(int row)
{
    const QModelIndex proxyIndex = m_filteredModel.index(row, 0);
    if (!proxyIndex.isValid()) {
        if (!m_selectedPath.isEmpty()) {
            m_selectedPath.clear();
            emit selectionChanged();
        }
        return;
    }
    const QModelIndex sourceIndex = m_filteredModel.mapToSource(proxyIndex);
    const QString path = sourceIndex.data(WorkpieceCatalogModel::FilePathRole).toString();
    if (path == m_selectedPath) return;
    m_selectedPath = path;
    emit selectionChanged();
}

bool WorkpieceManagerController::selectPath(const QString &path)
{
    const int sourceRow = m_catalogModel.rowForPath(path);
    if (sourceRow < 0) return false;
    const QModelIndex proxyIndex = m_filteredModel.mapFromSource(m_catalogModel.index(sourceRow, 0));
    if (!proxyIndex.isValid()) return false;
    const QString nextPath = m_catalogModel.index(sourceRow, 0)
                                 .data(WorkpieceCatalogModel::FilePathRole).toString();
    if (nextPath != m_selectedPath) {
        m_selectedPath = nextPath;
        emit selectionChanged();
    }
    return true;
}

std::optional<WorkpieceCatalogEntry> WorkpieceManagerController::selectedEntry() const
{
    const int row = m_catalogModel.rowForPath(m_selectedPath);
    const WorkpieceCatalogEntry *entry = m_catalogModel.entryAt(row);
    return entry ? std::optional<WorkpieceCatalogEntry>(*entry) : std::nullopt;
}

int WorkpieceManagerController::selectedProxyRow() const
{
    const int sourceRow = m_catalogModel.rowForPath(m_selectedPath);
    if (sourceRow < 0) return -1;
    const QModelIndex proxyIndex = m_filteredModel.mapFromSource(m_catalogModel.index(sourceRow, 0));
    return proxyIndex.isValid() ? proxyIndex.row() : -1;
}

QString WorkpieceManagerController::currentCategoryTitle() const
{
    if (m_filteredModel.categoryLevel() < 0) return QStringLiteral("工件列表");
    if (m_filteredModel.categoryLevel() == 1) {
        return QStringLiteral("%1 / %2")
            .arg(m_filteredModel.categoryParent(), m_filteredModel.categoryName());
    }
    return m_filteredModel.categoryName();
}

void WorkpieceManagerController::completeScan(TaskHandle *handle,
                                              const std::shared_ptr<PendingScan> &pending,
                                              const OperationResult &result)
{
    if (handle != m_scanHandle || pending->generation != m_scanGeneration) {
        handle->deleteLater();
        return;
    }
    m_scanHandle.clear();
    emit scanStateChanged(false);

    if (result) {
        applyCatalog(std::move(pending->entries), pending->preferredSelectionPath);
        m_loaded = true;
    } else if (result.code != ErrorCode::Cancelled) {
        emit errorOccurred(result.message);
    }
    emit scanFinished(result);
    handle->deleteLater();
}

void WorkpieceManagerController::applyCatalog(QVector<WorkpieceCatalogEntry> entries,
                                              const QString &preferredSelectionPath)
{
    m_catalogModel.setEntries(std::move(entries));
    m_categoryModel.rebuild(m_catalogModel.entries());

    if (!m_categoryModel.containsFilter(m_filteredModel.categoryName(),
                                        m_filteredModel.categoryParent(),
                                        m_filteredModel.categoryLevel())) {
        m_filteredModel.setCategoryFilter({}, {}, -1);
        emit filterChanged();
    } else {
        m_filteredModel.invalidate();
    }
    ensureVisibleSelection(preferredSelectionPath);
    emit catalogChanged();
}

void WorkpieceManagerController::ensureVisibleSelection(const QString &preferredPath)
{
    const QString candidate = preferredPath.isEmpty() ? m_selectedPath : normalizedPath(preferredPath);
    const int sourceRow = m_catalogModel.rowForPath(candidate);
    if (sourceRow >= 0) {
        const QModelIndex proxy = m_filteredModel.mapFromSource(m_catalogModel.index(sourceRow, 0));
        if (proxy.isValid()) {
            const QString selected = m_catalogModel.index(sourceRow, 0)
                                         .data(WorkpieceCatalogModel::FilePathRole).toString();
            const bool changed = selected != m_selectedPath;
            m_selectedPath = selected;
            if (changed || !preferredPath.isEmpty()) emit selectionChanged();
            return;
        }
    }

    const QModelIndex first = m_filteredModel.index(0, 0);
    const QString selected = first.isValid()
        ? first.data(WorkpieceCatalogModel::FilePathRole).toString() : QString();
    const bool changed = selected != m_selectedPath;
    m_selectedPath = selected;
    if (changed || !preferredPath.isEmpty()) emit selectionChanged();
}

QString WorkpieceManagerController::normalizedPath(const QString &path) const
{
    return path.trimmed().isEmpty() ? QString() : QFileInfo(path).absoluteFilePath();
}

} // namespace newvisi
