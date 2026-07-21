#ifndef NEWVISI_WORKPIECEMANAGERCONTROLLER_H
#define NEWVISI_WORKPIECEMANAGERCONTROLLER_H

#include "models/OperationResult.h"
#include "models/WorkpieceData.h"
#include "pages/workpiece_manager/WorkpieceCatalogModel.h"
#include "pages/workpiece_manager/WorkpieceCategoryModel.h"
#include "pages/workpiece_manager/WorkpieceFilterModel.h"

#include <QDir>
#include <QObject>
#include <QPointer>
#include <memory>
#include <optional>

namespace newvisi {

class TaskExecutor;
class TaskHandle;

class WorkpieceManagerController : public QObject
{
    Q_OBJECT

public:
    explicit WorkpieceManagerController(TaskExecutor &executor,
                                        QDir catalogRoot,
                                        QObject *parent = nullptr);
    ~WorkpieceManagerController() override;

    OperationResult activate();
    void deactivate();
    OperationResult refreshCatalog(const QString &preferredSelectionPath = {});
    void cancelScan();

    void setSearchQuery(const QString &query);
    void setCategoryFilter(const QString &name, const QString &parentName, int level);
    void selectProxyRow(int row);
    bool selectPath(const QString &path);

    WorkpieceCatalogModel &catalogModel() noexcept { return m_catalogModel; }
    WorkpieceCategoryModel &categoryModel() noexcept { return m_categoryModel; }
    WorkpieceFilterModel &filteredModel() noexcept { return m_filteredModel; }
    const WorkpieceFilterModel &filteredModel() const noexcept { return m_filteredModel; }

    std::optional<WorkpieceCatalogEntry> selectedEntry() const;
    QString selectedPath() const { return m_selectedPath; }
    int selectedProxyRow() const;
    int visibleCount() const { return m_filteredModel.rowCount(); }
    int totalCount() const { return m_catalogModel.rowCount(); }
    QString currentCategoryTitle() const;
    bool isScanning() const noexcept { return !m_scanHandle.isNull(); }
    bool hasLoadedCatalog() const noexcept { return m_loaded; }
    const QDir &catalogRoot() const noexcept { return m_catalogRoot; }

signals:
    void scanStateChanged(bool scanning);
    void catalogChanged();
    void filterChanged();
    void selectionChanged();
    void scanFinished(newvisi::OperationResult result);
    void errorOccurred(QString message);

private:
    struct PendingScan {
        QVector<WorkpieceCatalogEntry> entries;
        QString preferredSelectionPath;
        quint64 generation = 0;
    };

    void completeScan(TaskHandle *handle,
                      const std::shared_ptr<PendingScan> &pending,
                      const OperationResult &result);
    void applyCatalog(QVector<WorkpieceCatalogEntry> entries,
                      const QString &preferredSelectionPath);
    void ensureVisibleSelection(const QString &preferredPath = {});
    QString normalizedPath(const QString &path) const;

    TaskExecutor &m_executor;
    QDir m_catalogRoot;
    WorkpieceCatalogModel m_catalogModel;
    WorkpieceCategoryModel m_categoryModel;
    WorkpieceFilterModel m_filteredModel;
    QPointer<TaskHandle> m_scanHandle;
    QString m_selectedPath;
    quint64 m_scanGeneration = 0;
    bool m_active = false;
    bool m_loaded = false;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEMANAGERCONTROLLER_H
