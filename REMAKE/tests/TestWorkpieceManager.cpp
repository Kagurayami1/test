#include "models/CancellationToken.h"
#include "pages/workpiece_manager/WorkpieceCardView.h"
#include "pages/workpiece_manager/WorkpieceCatalogModel.h"
#include "pages/workpiece_manager/WorkpieceCategoryModel.h"
#include "pages/workpiece_manager/WorkpieceCommandController.h"
#include "pages/workpiece_manager/WorkpieceFilterModel.h"
#include "pages/workpiece_manager/WorkpieceManagerController.h"
#include "pages/workpiece_manager/WorkpieceManagerPage.h"
#include "services/TaskExecutor.h"
#include "services/ThumbnailService.h"
#include "services/WorkpieceDataService.h"

#include <QDialog>
#include <QApplication>
#include <QClipboard>
#include <QColor>
#include <QFile>
#include <QFrame>
#include <QLabel>
#include <QLineEdit>
#include <QPalette>
#include <QPushButton>
#include <QPlainTextEdit>
#include <QSemaphore>
#include <QSignalSpy>
#include <QStackedWidget>
#include <QTemporaryDir>
#include <QTest>
#include <QToolButton>
#include <QTreeView>
#include <atomic>
#include <memory>

using namespace newvisi;

namespace {

bool writeFile(const QString &path, const QByteArray &contents = "mesh")
{
    QDir().mkpath(QFileInfo(path).absolutePath());
    QFile file(path);
    return file.open(QIODevice::WriteOnly | QIODevice::Truncate)
           && file.write(contents) == contents.size();
}

WorkpieceCatalogEntry entry(const QString &path,
                            const QString &name,
                            const QString &category,
                            const QString &subcategory = {})
{
    WorkpieceCatalogEntry result;
    result.filePath = path;
    result.name = name;
    result.category = category;
    result.subcategory = subcategory;
    result.sizeBytes = 2048;
    result.modifiedAt = QDateTime::currentDateTime();
    result.kind = QFileInfo(path).suffix().compare(QStringLiteral("pcd"), Qt::CaseInsensitive) == 0
        ? WorkpieceKind::Pcd : WorkpieceKind::Stl;
    return result;
}

QByteArray validAsciiStl()
{
    return QByteArrayLiteral(
        "solid triangle\n"
        "facet normal 0 0 1\n"
        "outer loop\n"
        "vertex 0 0 0\n"
        "vertex 10 0 0\n"
        "vertex 0 10 0\n"
        "endloop\n"
        "endfacet\n"
        "endsolid triangle\n");
}

} // namespace

class WorkpieceManagerTests : public QObject
{
    Q_OBJECT

private slots:
    void serviceImportsRenamesDeletesAndSynchronizesSidecars()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QDir root(directory.filePath(QStringLiteral("catalog")));
        const QDir sourceDirectory(directory.filePath(QStringLiteral("source")));
        QVERIFY(QDir().mkpath(sourceDirectory.absolutePath()));
        const QString source = sourceDirectory.filePath(QStringLiteral("Fixture.STL"));
        const QString sourceSidecar = sourceDirectory.filePath(
            QStringLiteral("Fixture.welds.json"));
        QVERIFY(writeFile(source, validAsciiStl()));
        QVERIFY(writeFile(
            sourceSidecar,
            R"({"unit":"mm","welds":[{"weld_id":"w1","polyline_points_cad":[[0,0,0],[1,0,0]]}]})"));

        WorkpieceDataService service;
        QString firstPath;
        OperationResult result = service.importWorkpiece(
            source, root, QStringLiteral("Fixtures"), QStringLiteral("Deep"), firstPath);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(QFileInfo(firstPath).fileName(), QStringLiteral("Fixture.stl"));
        QVERIFY(QFileInfo::exists(firstPath));
        QVERIFY(QFileInfo::exists(service.weldSidecarPath(firstPath)));

        QString secondPath;
        result = service.importWorkpiece(
            source, root, QStringLiteral("Fixtures"), QStringLiteral("Deep"), secondPath);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(QFileInfo(secondPath).fileName(), QStringLiteral("Fixture_1.stl"));
        QVERIFY(QFileInfo::exists(service.weldSidecarPath(secondPath)));

        QString ignoredPath;
        result = service.renameWorkpiece(firstPath, QStringLiteral("Fixture_1"), ignoredPath);
        QVERIFY(!result.ok);
        QCOMPARE(result.code, ErrorCode::InvalidArgument);
        QVERIFY(QFileInfo::exists(firstPath));
        QVERIFY(QFileInfo::exists(service.weldSidecarPath(firstPath)));

        result = service.renameWorkpiece(firstPath, QStringLiteral("bad<name"), ignoredPath);
        QVERIFY(!result.ok);
        QCOMPARE(result.code, ErrorCode::InvalidArgument);
        result = service.renameWorkpiece(firstPath, QStringLiteral("Renamed"), ignoredPath);
        QVERIFY2(result.ok, qPrintable(result.message));
        const QString renamedPath = ignoredPath;
        QCOMPARE(QFileInfo(renamedPath).fileName(), QStringLiteral("Renamed.stl"));
        QVERIFY(!QFileInfo::exists(firstPath));
        QVERIFY(!QFileInfo::exists(service.weldSidecarPath(firstPath)));
        QVERIFY(QFileInfo::exists(service.weldSidecarPath(renamedPath)));

        const QFileDevice::Permissions readOnly = QFileDevice::ReadOwner
                                                   | QFileDevice::ReadUser;
        QVERIFY(QFile::setPermissions(renamedPath, readOnly));
        result = service.deleteWorkpiece(renamedPath);
        QVERIFY(!result.ok);
        QCOMPARE(result.code, ErrorCode::IoError);
        QVERIFY(QFileInfo::exists(renamedPath));
        QVERIFY(QFile::setPermissions(
            renamedPath, readOnly | QFileDevice::WriteOwner | QFileDevice::WriteUser));

        result = service.deleteWorkpiece(renamedPath);
        QVERIFY2(result.ok, qPrintable(result.message));
        QVERIFY(!QFileInfo::exists(renamedPath));
        QVERIFY(!QFileInfo::exists(service.weldSidecarPath(renamedPath)));
    }

    void importCancellationDoesNotLeavePartialFiles()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QDir root(directory.filePath(QStringLiteral("catalog")));
        const QString source = directory.filePath(QStringLiteral("Cancelled.stl"));
        QVERIFY(writeFile(source, validAsciiStl()));

        auto cancelled = std::make_shared<std::atomic_bool>(true);
        WorkpieceDataService service;
        QString importedPath;
        const OperationResult result = service.importWorkpiece(
            source, root, {}, {}, importedPath, CancellationToken(cancelled));
        QVERIFY(!result.ok);
        QCOMPARE(result.code, ErrorCode::Cancelled);
        QVERIFY(importedPath.isEmpty());
        QVERIFY(!QFileInfo::exists(root.filePath(QStringLiteral("Cancelled.stl"))));

        TaskExecutor executor;
        WorkpieceCommandController commands(
            executor, root, QDir(directory.filePath(QStringLiteral("cache"))));
        const OperationResult dialogCancelled = commands.importWorkpiece({});
        QVERIFY(!dialogCancelled.ok);
        QCOMPARE(dialogCancelled.code, ErrorCode::Cancelled);
        QVERIFY(!commands.isBusy());
    }

    void thumbnailTasksKeepIndependentContextAndRejectStaleResults()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString source = directory.filePath(QStringLiteral("Part.stl"));
        QVERIFY(writeFile(source, validAsciiStl()));
        const QDir cache(directory.filePath(QStringLiteral("cache")));

        TaskExecutor executor;
        std::atomic_int calls{0};
        QSemaphore firstStarted;
        QSemaphore releaseFirst;
        ThumbnailService thumbnails(
            executor, cache,
            [&](const WorkpieceCatalogEntry &, const QSize &size, QImage &image,
                const CancellationToken &) {
                const int call = ++calls;
                if (call == 1) {
                    firstStarted.release();
                    releaseFirst.tryAcquire(1, 5000);
                }
                image = QImage(size, QImage::Format_ARGB32_Premultiplied);
                image.fill(call == 1 ? QColor(Qt::red) : QColor(Qt::green));
                return OperationResult::success();
            });
        WorkpieceCatalogEntry workpiece = entry(source, QStringLiteral("Part"),
                                                QStringLiteral("未分类"));
        QSignalSpy readySpy(&thumbnails, &ThumbnailService::thumbnailReady);
        QSignalSpy failedSpy(&thumbnails, &ThumbnailService::thumbnailFailed);

        const quint64 firstRequest = thumbnails.requestThumbnail(workpiece, QSize(24, 24));
        QVERIFY(firstRequest > 0);
        QVERIFY(firstStarted.tryAcquire(1, 2000));
        const quint64 secondRequest = thumbnails.requestThumbnail(workpiece, QSize(32, 32));
        QVERIFY(secondRequest > firstRequest);
        QTRY_COMPARE_WITH_TIMEOUT(readySpy.count(), 1, 5000);
        const QList<QVariant> published = readySpy.at(0);
        QCOMPARE(published.at(2).toULongLong(), secondRequest);
        const QImage latest = published.at(1).value<QImage>();
        QCOMPARE(latest.size(), QSize(32, 32));
        QCOMPARE(latest.pixelColor(0, 0), QColor(Qt::green));

        releaseFirst.release();
        QTRY_COMPARE_WITH_TIMEOUT(executor.activeTaskCount(), 0, 5000);
        QCOMPARE(readySpy.count(), 1);
        QCOMPARE(failedSpy.count(), 0);

        const int generatedBeforeCacheRead = calls.load();
        const quint64 cacheRequest = thumbnails.requestThumbnail(workpiece, QSize(32, 32));
        QVERIFY(cacheRequest > secondRequest);
        QTRY_COMPARE_WITH_TIMEOUT(readySpy.count(), 2, 5000);
        QCOMPARE(calls.load(), generatedBeforeCacheRead);
        QVERIFY(QFileInfo::exists(
            ThumbnailService::cachePathForWorkpiece(cache, source)));

        const QString legacyRoot = qEnvironmentVariable("NEWVISI_LEGACY_ROOT").trimmed();
        const QString legacyStl = QDir(legacyRoot).filePath(
            QStringLiteral("resources/stl/Link_6_gray.STL"));
        if (!legacyRoot.isEmpty() && QFileInfo::exists(legacyStl)) {
            TaskExecutor legacyExecutor;
            ThumbnailService legacyThumbnails(
                legacyExecutor, QDir(directory.filePath(QStringLiteral("legacy-cache"))));
            WorkpieceCatalogEntry legacyEntry = entry(
                legacyStl, QStringLiteral("Link_6_gray"), QStringLiteral("未分类"));
            QSignalSpy legacyReady(&legacyThumbnails, &ThumbnailService::thumbnailReady);
            QSignalSpy legacyFailed(&legacyThumbnails, &ThumbnailService::thumbnailFailed);
            QVERIFY(legacyThumbnails.requestThumbnail(legacyEntry) > 0);
            QTRY_VERIFY_WITH_TIMEOUT(legacyReady.count() + legacyFailed.count() > 0, 10000);
            if (!legacyFailed.isEmpty()) {
                const OperationResult failure = legacyFailed.at(0).at(1).value<OperationResult>();
                QFAIL(qPrintable(failure.message));
            }
            QCOMPARE(legacyReady.count(), 1);
        }
    }

    void serviceScansEmptyNestedCaseInsensitiveAndSidecars()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QDir root(directory.path());
        WorkpieceDataService service;

        QVector<WorkpieceCatalogEntry> entries;
        OperationResult result = service.scanCatalog(root, entries, CancellationToken());
        QVERIFY2(result.ok, qPrintable(result.message));
        QVERIFY(entries.isEmpty());

        const QString rootStl = root.filePath(QStringLiteral("RootPart.STL"));
        const QString nestedPcd = root.filePath(QStringLiteral("Fixtures/Deep/NestedPart.PcD"));
        QVERIFY(writeFile(rootStl));
        QVERIFY(writeFile(nestedPcd));
        QVERIFY(writeFile(root.filePath(QStringLiteral("Fixtures/ignore.txt"))));
        QVERIFY(writeFile(
            root.filePath(QStringLiteral("RootPart.welds.json")),
            R"({"unit":"mm","welds":[{"weld_id":"w1","polyline_points_cad":[[0,0,0],[1,0,0]]},{"weld_id":"w2","polyline_points_cad":[[0,0,0],[0,1,0]]}]})"));

        result = service.scanCatalog(root, entries, CancellationToken());
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(entries.size(), 2);

        const auto rootEntry = std::find_if(entries.cbegin(), entries.cend(),
                                            [](const WorkpieceCatalogEntry &value) {
            return value.name == QStringLiteral("RootPart");
        });
        QVERIFY(rootEntry != entries.cend());
        QCOMPARE(rootEntry->category, QStringLiteral("未分类"));
        QVERIFY(rootEntry->subcategory.isEmpty());
        QVERIFY(rootEntry->hasWeldSidecar);
        QCOMPARE(rootEntry->weldCount, 2);

        const auto nestedEntry = std::find_if(entries.cbegin(), entries.cend(),
                                              [](const WorkpieceCatalogEntry &value) {
            return value.name == QStringLiteral("NestedPart");
        });
        QVERIFY(nestedEntry != entries.cend());
        QCOMPARE(nestedEntry->category, QStringLiteral("Fixtures"));
        QCOMPARE(nestedEntry->subcategory, QStringLiteral("Deep"));
        QCOMPARE(nestedEntry->kind, WorkpieceKind::Pcd);

        auto cancelled = std::make_shared<std::atomic_bool>(true);
        result = service.scanCatalog(root, entries, CancellationToken(cancelled));
        QVERIFY(!result.ok);
        QCOMPARE(result.code, ErrorCode::Cancelled);
        QVERIFY(entries.isEmpty());
    }

    void modelsCombineNestedCategoryAndSearchFilters()
    {
        WorkpieceCatalogModel catalog;
        catalog.setEntries({entry(QStringLiteral("C:/catalog/root.STL"),
                                  QStringLiteral("Root"), QStringLiteral("未分类")),
                            entry(QStringLiteral("C:/catalog/Fixtures/Deep/NestedPart.PCD"),
                                  QStringLiteral("NestedPart"), QStringLiteral("Fixtures"),
                                  QStringLiteral("Deep")),
                            entry(QStringLiteral("C:/catalog/Fixtures/Other/Bracket.stl"),
                                  QStringLiteral("Bracket"), QStringLiteral("Fixtures"),
                                  QStringLiteral("Other"))});

        WorkpieceCategoryModel categories;
        categories.rebuild(catalog.entries());
        QCOMPARE(categories.rowCount(), 3);
        const QModelIndex fixtures = categories.indexForFilter(
            QStringLiteral("Fixtures"), {}, 0);
        QVERIFY(fixtures.isValid());
        QCOMPARE(fixtures.data(WorkpieceCategoryModel::CountRole).toInt(), 2);
        const QModelIndex fixtureCount = categories.index(
            fixtures.row(), 1, fixtures.parent());
        QCOMPARE(fixtureCount.data(Qt::TextAlignmentRole).toInt(),
                 int(Qt::AlignHCenter | Qt::AlignVCenter));
        QCOMPARE(categories.rowCount(fixtures), 2);
        QVERIFY(categories.indexForFilter(QStringLiteral("Deep"),
                                          QStringLiteral("Fixtures"), 1).isValid());

        WorkpieceFilterModel filter;
        filter.setSourceModel(&catalog);
        filter.setCategoryFilter(QStringLiteral("Deep"), QStringLiteral("Fixtures"), 1);
        filter.setSearchQuery(QStringLiteral("nestedpart.pcd"));
        QCOMPARE(filter.rowCount(), 1);
        QCOMPARE(filter.index(0, 0).data(WorkpieceCatalogModel::NameRole).toString(),
                 QStringLiteral("NestedPart"));
        filter.setSearchQuery(QStringLiteral("bracket"));
        QCOMPARE(filter.rowCount(), 0);
        filter.setCategoryFilter({}, {}, -1);
        QCOMPARE(filter.rowCount(), 1);
    }

    void pageLoadsInBackgroundUsesModelViewAndSynchronizesSelection()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QDir root(directory.path());
        const QString rootPart = root.filePath(QStringLiteral("RootPart.stl"));
        const QString nestedPart = root.filePath(QStringLiteral("Fixtures/Deep/NestedPart.PCD"));
        const QString otherPart = root.filePath(QStringLiteral("Fixtures/Other/Bracket.stl"));
        QVERIFY(writeFile(rootPart));
        QVERIFY(writeFile(nestedPart));
        QVERIFY(writeFile(otherPart));

        TaskExecutor executor;
        WorkpieceManagerPage page(executor, root);
        page.resize(1440, 785);
        page.show();
        QVERIFY(page.onPageActivated());
        QVERIFY(page.isScanning());
        QTRY_VERIFY_WITH_TIMEOUT(!page.isScanning(), 5000);
        QVERIFY(page.controller().hasLoadedCatalog());
        QCOMPARE(page.controller().totalCount(), 3);
        QCOMPARE(page.controller().visibleCount(), 3);

        auto *cards = page.findChild<WorkpieceCardView *>(QStringLiteral("workpieceGrid"));
        auto *files = page.findChild<QTreeView *>(QStringLiteral("fileList"));
        auto *categories = page.findChild<QTreeView *>(QStringLiteral("categoryList"));
        auto *sidebar = page.findChild<QFrame *>(QStringLiteral("workpieceSidebar"));
        auto *content = page.findChild<QFrame *>(QStringLiteral("workpieceContentFrame"));
        auto *details = page.findChild<QFrame *>(QStringLiteral("workpieceDetailPanel"));
        auto *detailHeader = page.findChild<QWidget *>(QStringLiteral("detailPanelHeaderWidget"));
        auto *detailPreview = page.findChild<QFrame *>(QStringLiteral("workpiecePreviewFrame"));
        auto *detailsButton = page.findChild<QPushButton *>(
            QStringLiteral("detailsWorkpieceButton"));
        auto *closeDetailsButton = page.findChild<QToolButton *>(
            QStringLiteral("closeDetailPanelButton"));
        auto *largePreview = page.findChild<QPushButton *>(QStringLiteral("largePreviewButton"));
        QVERIFY(cards);
        QVERIFY(files);
        QVERIFY(categories);
        QVERIFY(sidebar);
        QVERIFY(content);
        QVERIFY(details);
        QVERIFY(detailHeader);
        QVERIFY(detailPreview);
        QVERIFY(detailsButton);
        QVERIFY(closeDetailsButton);
        QVERIFY(largePreview);
        QCOMPARE(cards->model(), &page.controller().filteredModel());
        QCOMPARE(files->model(), &page.controller().filteredModel());
        QCOMPARE(files->selectionModel(), cards->selectionModel());
        QVERIFY(page.findChild<QFrame *>(QStringLiteral("workpieceCardTemplate")) == nullptr);
        QCOMPARE(sidebar->width(), 250);
        QCOMPARE(details->width(), 320);
        QVERIFY(content->width() > 870);
        QCOMPARE(cards->visualRect(cards->model()->index(0, 0)).top(),
                 cards->visualRect(cards->model()->index(1, 0)).top());
        QVERIFY(cards->visualRect(cards->model()->index(1, 0)).left()
                > cards->visualRect(cards->model()->index(0, 0)).left());
        QVERIFY(!details->isVisible());
        QVERIFY(detailsButton->isEnabled());

        QVERIFY(page.controller().selectPath(nestedPart));
        QCOMPARE(page.selectedPath(), QFileInfo(nestedPart).absoluteFilePath());
        QVERIFY(detailsButton->isEnabled());
        QVERIFY(!details->isVisible());
        detailsButton->click();
        QVERIFY(details->isVisible());
        QTRY_COMPARE(content->width(), 870);
        QCOMPARE(detailHeader->height(), 28);
        QVERIFY(detailPreview->height() >= 400);
        QCOMPARE(largePreview->height(), 40);
        auto *search = page.findChild<QLineEdit *>(QStringLiteral("searchField"));
        auto *nameValue = page.findChild<QLabel *>(QStringLiteral("workpieceNameValueLabel"));
        auto *pathValue = page.findChild<QPlainTextEdit *>(
            QStringLiteral("workpiecePathValueEdit"));
        auto *formatField = page.findChild<QLabel *>(QStringLiteral("workpieceFormatFieldLabel"));
        auto *weldValue = page.findChild<QLabel *>(
            QStringLiteral("workpieceWeldSidecarValueLabel"));
        QVERIFY(search);
        QVERIFY(nameValue);
        QVERIFY(pathValue);
        QVERIFY(formatField);
        QVERIFY(weldValue);
        QCOMPARE(formatField->palette().color(QPalette::WindowText), QColor(Qt::white));
        QCOMPARE(weldValue->palette().color(QPalette::WindowText), QColor(Qt::white));
        QCOMPARE(pathValue->palette().color(QPalette::Text), QColor(Qt::white));
        QVERIFY(page.controller().selectPath(otherPart));
        QCOMPARE(nameValue->text(), QStringLiteral("Bracket"));
        QVERIFY(details->isVisible());
        QVERIFY(page.controller().selectPath(nestedPart));
        QCOMPARE(nameValue->text(), QStringLiteral("NestedPart"));
        QVERIFY(details->isVisible());
        search->setText(QStringLiteral("nestedpart.pcd"));
        QCOMPARE(page.controller().visibleCount(), 1);
        QCOMPARE(page.selectedPath(), QFileInfo(nestedPart).absoluteFilePath());
        QCOMPARE(nameValue->text(), QStringLiteral("NestedPart"));
        QCOMPARE(pathValue->toPlainText(), QFileInfo(nestedPart).absoluteFilePath());
        QCOMPARE(pathValue->toolTip(), QFileInfo(nestedPart).absoluteFilePath());
        QVERIFY(pathValue->textInteractionFlags().testFlag(Qt::TextSelectableByMouse));
        QVERIFY(pathValue->textInteractionFlags().testFlag(Qt::TextSelectableByKeyboard));
        pathValue->selectAll();
        pathValue->copy();
        QCOMPARE(QApplication::clipboard()->text(), QFileInfo(nestedPart).absoluteFilePath());

        closeDetailsButton->click();
        QVERIFY(!details->isVisible());
        search->clear();
        QVERIFY(page.controller().selectPath(otherPart));
        QCOMPARE(page.selectedPath(), QFileInfo(otherPart).absoluteFilePath());
        QVERIFY(!details->isVisible());
        QVERIFY(page.controller().selectPath(nestedPart));
        QVERIFY(!details->isVisible());

        search->setText(QStringLiteral("no-match"));
        QCOMPARE(page.controller().visibleCount(), 0);
        QVERIFY(page.selectedPath().isEmpty());
        QCOMPARE(nameValue->text(), QStringLiteral("-"));
        QVERIFY(!details->isVisible());
        QVERIFY(!detailsButton->isEnabled());

        search->clear();
        page.controller().setCategoryFilter({}, {}, -1);
        QVERIFY(page.controller().selectPath(nestedPart));
        const QString renamedPart = root.filePath(QStringLiteral("Fixtures/Deep/RenamedPart.PCD"));
        QVERIFY(QFile::rename(nestedPart, renamedPart));
        QVERIFY(page.refreshCatalog(renamedPart));
        QTRY_VERIFY_WITH_TIMEOUT(!page.isScanning(), 5000);
        QCOMPARE(page.selectedPath(), QFileInfo(renamedPart).absoluteFilePath());
        QCOMPARE(nameValue->text(), QStringLiteral("RenamedPart"));

        QSignalSpy previewSpy(&page, &WorkpieceManagerPage::previewRequested);
        const int selectedRow = page.controller().selectedProxyRow();
        const QModelIndex selectedIndex = page.controller().filteredModel().index(selectedRow, 0);
        QVERIFY(selectedIndex.isValid());
        QVERIFY(QMetaObject::invokeMethod(cards, "doubleClicked", Qt::DirectConnection,
                                          Q_ARG(QModelIndex, selectedIndex)));
        QCOMPARE(previewSpy.count(), 1);
        QCOMPARE(previewSpy.takeFirst().at(0).toString(), QFileInfo(renamedPart).absoluteFilePath());
        QVERIFY(!details->isVisible());

        page.onPageDeactivated();
    }

    void pageOperationsRefreshOnlyItsCatalogAndUseDialogFlows()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QDir catalog(directory.filePath(QStringLiteral("catalog")));
        const QDir cache(directory.filePath(QStringLiteral("cache")));
        const QDir sourceDirectory(directory.filePath(QStringLiteral("source")));
        QVERIFY(QDir().mkpath(sourceDirectory.absolutePath()));
        const QString source = sourceDirectory.filePath(QStringLiteral("Imported.stl"));
        QVERIFY(writeFile(source, validAsciiStl()));
        QVERIFY(writeFile(
            sourceDirectory.filePath(QStringLiteral("Imported.welds.json")),
            R"({"unit":"mm","welds":[{"weld_id":"w1","polyline_points_cad":[[0,0,0],[1,0,0]]}]})"));

        TaskExecutor executor;
        WorkpieceManagerPage page(executor, catalog, cache);
        page.resize(1440, 785);
        page.show();
        QVERIFY(page.onPageActivated());
        QTRY_VERIFY_WITH_TIMEOUT(!page.isScanning(), 5000);
        QCOMPARE(page.controller().totalCount(), 0);

        auto *addButton = page.findChild<QPushButton *>(QStringLiteral("addWorkpieceButton"));
        auto *renameButton = page.findChild<QPushButton *>(QStringLiteral("renameWorkpieceButton"));
        auto *deleteButton = page.findChild<QPushButton *>(QStringLiteral("deleteWorkpieceButton"));
        auto *renameDialog = page.findChild<QDialog *>(QStringLiteral("renameDialog"));
        auto *deleteDialog = page.findChild<QDialog *>(QStringLiteral("deleteDialog"));
        auto *renameField = page.findChild<QLineEdit *>(QStringLiteral("renameField"));
        QVERIFY(addButton);
        QVERIFY(renameButton);
        QVERIFY(deleteButton);
        QVERIFY(renameDialog);
        QVERIFY(deleteDialog);
        QVERIFY(renameField);
        QVERIFY(addButton->isEnabled());
        QVERIFY(!renameButton->isEnabled());
        QVERIFY(!deleteButton->isEnabled());

        QSignalSpy commandSpy(&page.commandController(),
                              &WorkpieceCommandController::operationFinished);
        QVERIFY(page.commandController().importWorkpiece(source));
        QTRY_COMPARE_WITH_TIMEOUT(commandSpy.count(), 1, 5000);
        QTRY_VERIFY_WITH_TIMEOUT(!page.isScanning(), 5000);
        QCOMPARE(page.controller().totalCount(), 1);
        QVERIFY(renameButton->isEnabled());
        QVERIFY(deleteButton->isEnabled());
        const QString importedPath = page.selectedPath();
        QVERIFY(QFileInfo::exists(importedPath));
        QVERIFY(QFileInfo::exists(WorkpieceDataService().weldSidecarPath(importedPath)));
        QTRY_COMPARE_WITH_TIMEOUT(
            page.controller().catalogModel().thumbnailStateForPath(importedPath),
            QStringLiteral("ready"), 5000);
        QVERIFY(!page.controller().catalogModel().thumbnailForPath(importedPath).isNull());
        const QString importedCache = ThumbnailService::cachePathForWorkpiece(cache, importedPath);
        QVERIFY(QFileInfo::exists(importedCache));

        renameButton->click();
        QTRY_VERIFY(renameDialog->isVisible());
        renameField->setText(QStringLiteral("RenamedByDialog"));
        renameDialog->accept();
        QTRY_COMPARE_WITH_TIMEOUT(commandSpy.count(), 2, 5000);
        QTRY_VERIFY_WITH_TIMEOUT(!page.isScanning(), 5000);
        QCOMPARE(QFileInfo(page.selectedPath()).completeBaseName(),
                 QStringLiteral("RenamedByDialog"));
        QVERIFY(!QFileInfo::exists(importedPath));
        QVERIFY(QFileInfo::exists(WorkpieceDataService().weldSidecarPath(page.selectedPath())));
        QVERIFY(!QFileInfo::exists(importedCache));
        QTRY_COMPARE_WITH_TIMEOUT(
            page.controller().catalogModel().thumbnailStateForPath(page.selectedPath()),
            QStringLiteral("ready"), 5000);

        const QString renamedPath = page.selectedPath();
        const QString renamedCache = ThumbnailService::cachePathForWorkpiece(cache, renamedPath);
        QVERIFY(QFileInfo::exists(renamedCache));
        deleteButton->click();
        QTRY_VERIFY(deleteDialog->isVisible());
        deleteDialog->accept();
        QTRY_COMPARE_WITH_TIMEOUT(commandSpy.count(), 3, 5000);
        QTRY_VERIFY_WITH_TIMEOUT(!page.isScanning(), 5000);
        QCOMPARE(page.controller().totalCount(), 0);
        QVERIFY(!QFileInfo::exists(renamedPath));
        QVERIFY(!QFileInfo::exists(renamedCache));
        QVERIFY(addButton->isEnabled());
        QVERIFY(!renameButton->isEnabled());
        QVERIFY(!deleteButton->isEnabled());

        page.onPageDeactivated();
    }
};

int runWorkpieceManagerTests(int argc, char **argv)
{
    WorkpieceManagerTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestWorkpieceManager.moc"
