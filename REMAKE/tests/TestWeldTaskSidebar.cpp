#include "models/WeldTaskData.h"
#include "pages/task_execution/TaskExecutionPage.h"
#include "pages/task_execution/WeldTaskModel.h"
#include "pages/task_execution/WeldTaskSidebar.h"
#include "services/WeldTaskService.h"

#include <QFile>
#include <QLabel>
#include <QProgressBar>
#include <QPushButton>
#include <QTableView>
#include <QTableWidget>
#include <QTemporaryDir>
#include <QTest>
#include <QToolButton>

using namespace newvisi;

namespace {

bool writeUtf8(const QString &path, const QByteArray &contents)
{
    QFile file(path);
    if (!file.open(QIODevice::WriteOnly)) return false;
    return file.write(contents) == contents.size();
}

QVector<WeldTaskRecord> makeTasks(int count)
{
    QVector<WeldTaskRecord> tasks;
    const QStringList processes = WeldTaskModel::processOptions();
    tasks.reserve(count);
    for (int index = 0; index < count; ++index) {
        tasks.append({QStringLiteral("W%1").arg(index + 1, 3, 10, QLatin1Char('0')),
                      index % 2 == 0,
                      index == 0 ? QStringLiteral("执行中") : QStringLiteral("待执行"),
                      processes.at(index % processes.size())});
    }
    return tasks;
}

bool writeWorkpieceAndSidecar(const QDir &directory,
                              int seamCount,
                              QString &workpiecePath)
{
    workpiecePath = directory.filePath(QStringLiteral("part.stl"));
    if (!writeUtf8(workpiecePath, "solid part\nendsolid part\n")) return false;
    QByteArray welds;
    for (int index = 0; index < seamCount; ++index) {
        if (!welds.isEmpty()) welds.append(',');
        welds.append(QStringLiteral(
            "{\"weld_id\":\"W%1\",\"status\":\"accepted\","
            "\"polyline_points_cad\":[[0,%2,0],[10,%2,0]]}")
                         .arg(index + 1, 3, 10, QLatin1Char('0'))
                         .arg(index)
                         .toUtf8());
    }
    return writeUtf8(directory.filePath(QStringLiteral("part.welds.json")),
                     QByteArray("{\"unit\":\"mm\",\"welds\":[")
                         + welds + "]}");
}

} // namespace

class WeldTaskSidebarTests : public QObject
{
    Q_OBJECT

private slots:
    void modelSupportsEmptyOneEightAndArbitraryTaskCounts()
    {
        const QList<int> counts{0, 1, 8, 13};
        for (int count : counts) {
            WeldTaskModel model;
            model.replaceTasks(makeTasks(count));
            QCOMPARE(model.rowCount(), count);
            QCOMPARE(model.selectedCount(), (count + 1) / 2);
            QCOMPARE(model.selectedPercent(),
                     count == 0 ? 0 : ((count + 1) / 2) * 100 / count);
            QCOMPARE(model.allSelected(), count == 1);

            model.selectAll(true);
            QCOMPARE(model.selectedCount(), count);
            QCOMPARE(model.selectedPercent(), count == 0 ? 0 : 100);
            QCOMPARE(model.allSelected(), count > 0);

            model.selectAll(false);
            QCOMPARE(model.selectedCount(), 0);
            QCOMPARE(model.selectedPercent(), 0);
            QVERIFY(!model.allSelected());

            if (count > 0) {
                const QModelIndex process = model.index(0, WeldTaskModel::ProcessNumberColumn);
                QVERIFY(model.setData(process, QStringLiteral("WPS-005"), Qt::EditRole));
                QCOMPARE(model.data(process, Qt::DisplayRole).toString(),
                         QStringLiteral("WPS-005"));
                QVERIFY(!model.setData(process, QStringLiteral("INVALID"), Qt::EditRole));
                QCOMPARE(model.data(process, Qt::DisplayRole).toString(),
                         QStringLiteral("WPS-005"));
            }
        }
    }

    void serviceLoadsExplicitDatasetAndImportedWorkpieceSidecar()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString defaultPath = QDir(directory.path()).filePath(QStringLiteral("tasks.json"));
        QVERIFY(writeUtf8(
            defaultPath,
            R"({"schema_version":1,"data_source":"demo","workpiece":"Fixture-A","seam_group":"Group-7","tasks":[{"seam_id":"W100","selected":true,"status":"待执行","process_no":"WPS-002"}]})"));

        WeldTaskService service(defaultPath);
        WeldTaskDataset dataset;
        QVERIFY(service.loadDefault(dataset));
        QCOMPARE(dataset.workpiece, QStringLiteral("Fixture-A"));
        QCOMPARE(dataset.seamGroup, QStringLiteral("Group-7"));
        QCOMPARE(dataset.tasks.size(), 1);
        QVERIFY(dataset.source.isDemo());

        QString workpiecePath;
        QVERIFY(writeWorkpieceAndSidecar(QDir(directory.path()), 3, workpiecePath));
        QVERIFY(service.loadForWorkpiece(workpiecePath,
                                         QStringLiteral("导入组"),
                                         dataset));
        QCOMPARE(dataset.workpiece, QStringLiteral("part"));
        QCOMPARE(dataset.seamGroup, QStringLiteral("导入组"));
        QCOMPARE(dataset.tasks.size(), 3);
        QCOMPARE(dataset.tasks.first().seamId, QStringLiteral("W001"));
        QVERIFY(dataset.tasks.first().selected);
        QVERIFY(!dataset.tasks.at(1).selected);
        QCOMPARE(dataset.tasks.at(2).processNumber, QStringLiteral("WPS-001"));
        QCOMPARE(dataset.source.kind, DataSourceKind::File);
    }

    void sidebarMatchesLegacyLayoutAndKeepsAllRuntimeValuesModelDriven()
    {
        WeldTaskSidebar sidebar;
        QVERIFY(sidebar.loadDefaultTasks());
        sidebar.resize(320, 785);
        sidebar.show();
        QCoreApplication::processEvents();

        auto *table = sidebar.findChild<QTableView *>(QStringLiteral("weldTaskTableView"));
        auto *summary = sidebar.findChild<QLabel *>(QStringLiteral("selectedSummaryLabel"));
        auto *percent = sidebar.findChild<QLabel *>(QStringLiteral("selectedProgressPercentLabel"));
        auto *progress = sidebar.findChild<QProgressBar *>(QStringLiteral("selectedProgressBar"));
        auto *selectAll = sidebar.findChild<QPushButton *>(QStringLiteral("selectAllTasksButton"));
        QVERIFY(table);
        QVERIFY(summary);
        QVERIFY(percent);
        QVERIFY(progress);
        QVERIFY(selectAll);
        QVERIFY(sidebar.findChild<QTableWidget *>() == nullptr);
        QCOMPARE(table->model(), &sidebar.model());
        QCOMPARE(table->geometry().top(), 138);
        QCOMPARE(table->geometry().bottom() + 1, 699);
        QCOMPARE(sidebar.model().rowCount(), 8);
        QCOMPARE(sidebar.workpieceText(), QStringLiteral("演示：WELD-CELL-09"));
        QCOMPARE(sidebar.seamGroupText(), QStringLiteral("演示：焊缝组A1"));
        QCOMPARE(summary->text(), QStringLiteral("已选择: 3 / 8"));
        QCOMPARE(percent->text(), QStringLiteral("任务进度: 37%"));
        QCOMPARE(progress->value(), 37);
        QCOMPARE(selectAll->text(), QStringLiteral("全选任务"));
        QVERIFY(table->itemDelegateForColumn(WeldTaskModel::ProcessNumberColumn));
        QVERIFY(table->itemDelegateForColumn(WeldTaskModel::SelectedColumn));
        QVERIFY(sidebar.styleSheet().contains(QStringLiteral("outline: none")));
        QVERIFY(table->selectionModel()->isRowSelected(
            0, table->rootIndex()));

        selectAll->click();
        QCOMPARE(sidebar.model().selectedCount(), 8);
        QCOMPARE(summary->text(), QStringLiteral("已选择: 8 / 8"));
        QCOMPARE(progress->value(), 100);
        QCOMPARE(selectAll->text(), QStringLiteral("全部取消"));

        selectAll->click();
        QCOMPARE(sidebar.model().selectedCount(), 0);
        QCOMPARE(summary->text(), QStringLiteral("已选择: 0 / 8"));
        QCOMPARE(progress->value(), 0);
        QCOMPARE(selectAll->text(), QStringLiteral("全选任务"));

        const QModelIndex thirdRowSelectionCell = sidebar.model().index(
            2, WeldTaskModel::SelectedColumn);
        const QRect thirdRowRect = table->visualRect(thirdRowSelectionCell);
        QTest::mouseClick(table->viewport(), Qt::LeftButton,
                          Qt::NoModifier, thirdRowRect.center());
        QCOMPARE(sidebar.model().activeRow(), 2);
        QCOMPARE(table->currentIndex(), thirdRowSelectionCell);
        QCOMPARE(sidebar.model().data(thirdRowSelectionCell, Qt::CheckStateRole).toInt(),
                 static_cast<int>(Qt::Checked));
        QCOMPARE(sidebar.model().selectedCount(), 1);
        QCOMPARE(selectAll->text(), QStringLiteral("全选任务"));
        QVERIFY(table->selectionModel()->isRowSelected(
            2, table->rootIndex()));

        selectAll->click();
        QCOMPARE(sidebar.model().selectedCount(), 8);
        QCOMPARE(selectAll->text(), QStringLiteral("全部取消"));

        const QModelIndex process = sidebar.model().index(
            0, WeldTaskModel::ProcessNumberColumn);
        QVERIFY(sidebar.model().setData(process,
                                        QStringLiteral("WPS-005"),
                                        Qt::EditRole));
        QCOMPARE(sidebar.model().data(process).toString(),
                 QStringLiteral("WPS-005"));

    }

    void pageActivationLoadsOnceAndWorkpieceImportReplacesTheDataset()
    {
        TaskExecutionPage page;
        QVERIFY(page.onPageActivated());
        QCOMPARE(page.taskSidebar().model().rowCount(), 8);

        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        QString workpiecePath;
        QVERIFY(writeWorkpieceAndSidecar(QDir(directory.path()), 2, workpiecePath));
        QVERIFY(page.loadWorkpieceTasks(workpiecePath, QStringLiteral("新焊缝组")));
        QCOMPARE(page.taskSidebar().model().rowCount(), 2);
        QCOMPARE(page.taskSidebar().workpieceText(), QStringLiteral("part"));
        QCOMPARE(page.taskSidebar().seamGroupText(), QStringLiteral("新焊缝组"));
        QCOMPARE(page.taskSidebar().selectedSummary(), QStringLiteral("已选择: 1 / 2"));
        QCOMPARE(page.taskSidebar().selectedProgress(), 50);

        auto *refresh = page.taskSidebar().findChild<QToolButton *>(
            QStringLiteral("refreshTaskListButton"));
        QVERIFY(refresh);
        refresh->click();
        QCOMPARE(page.taskSidebar().model().rowCount(), 2);
        QCOMPARE(page.taskSidebar().workpieceText(), QStringLiteral("part"));

        page.onPageDeactivated();
        QVERIFY(page.onPageActivated());
        QCOMPARE(page.taskSidebar().model().rowCount(), 2);
        QCOMPARE(page.taskSidebar().workpieceText(), QStringLiteral("part"));
    }
};

int runWeldTaskSidebarTests(int argc, char **argv)
{
    WeldTaskSidebarTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestWeldTaskSidebar.moc"
