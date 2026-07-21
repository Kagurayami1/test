#include "app/AppContext.h"
#include "models/PageId.h"
#include "services/AppLogService.h"
#include "services/ResourceLocator.h"
#include "services/TaskExecutor.h"
#include "shell/IPageLifecycle.h"
#include "shell/MainWindow.h"
#include "shell/PageRegistry.h"

#include <QFile>
#include <QSignalSpy>
#include <QTemporaryDir>
#include <QTest>
#include <QThread>
#include <QToolButton>

#include <utility>

using namespace newvisi;

namespace {

class LifecyclePage : public QWidget, public IPageLifecycle
{
public:
    LifecyclePage(QString name, QStringList &events, QWidget *parent)
        : QWidget(parent), m_name(std::move(name)), m_events(events)
    {
    }

    OperationResult onPageActivated() override
    {
        m_events.append(m_name + QStringLiteral(":activate"));
        return OperationResult::success();
    }

    void onPageDeactivated() override
    {
        m_events.append(m_name + QStringLiteral(":deactivate"));
    }

private:
    QString m_name;
    QStringList &m_events;
};

} // namespace

class FoundationTests : public QObject
{
    Q_OBJECT

private slots:
    void resourceLocatorRejectsUnsafeAndFindsFiles()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        QVERIFY(resources.isValid());
        QVERIFY(runtime.isValid());
        QFile fixture(QDir(resources.path()).filePath(QStringLiteral("fixture.txt")));
        QVERIFY(fixture.open(QIODevice::WriteOnly));
        fixture.write("ok");
        fixture.close();

        ResourceLocator locator(QDir(resources.path()), QDir(runtime.path()));
        QVERIFY(locator.validateResource(QStringLiteral("fixture.txt")));
        QVERIFY(!locator.validateResource(QStringLiteral("../fixture.txt")));
        QVERIFY(locator.resourcePath(QDir::rootPath()).isEmpty());
        const QString output = locator.runtimePath(QStringLiteral("logs/app.log"));
        QVERIFY(output.startsWith(QDir(runtime.path()).absolutePath()));
        QVERIFY(QFileInfo(output).absoluteDir().exists());
    }

    void logServiceWritesExplicitRuntimeFile()
    {
        QTemporaryDir runtime;
        const QString path = QDir(runtime.path()).filePath(QStringLiteral("logs/test.jsonl"));
        AppLogService log(path);
        QSignalSpy spy(&log, &AppLogService::entryAdded);
        log.append(LogLevel::Warning, QStringLiteral("离线后端"), QStringLiteral("test"));
        QCOMPARE(spy.count(), 1);
        QCOMPARE(log.entries().size(), 1);
        QFile file(path);
        QVERIFY(file.open(QIODevice::ReadOnly | QIODevice::Text));
        QVERIFY(file.readAll().contains("离线后端"));
    }

    void taskExecutorCompletesAndCancels()
    {
        TaskExecutor executor;
        TaskHandle *normal = executor.submit(QStringLiteral("normal"), [](const CancellationToken &) {
            return OperationResult::success(QStringLiteral("done"));
        });
        QSignalSpy normalSpy(normal, &TaskHandle::finished);
        QVERIFY(normalSpy.wait(2000));
        QVERIFY(normal->result());
        QCOMPARE(normal->result().message, QStringLiteral("done"));

        TaskHandle *cancelled = executor.submit(QStringLiteral("cancelled"), [](const CancellationToken &token) {
            for (int i = 0; i < 100; ++i) {
                if (token.isCancellationRequested()) {
                    return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("cancelled"));
                }
                QThread::msleep(2);
            }
            return OperationResult::success();
        });
        QSignalSpy cancelledSpy(cancelled, &TaskHandle::finished);
        cancelled->cancel();
        QVERIFY(cancelledSpy.wait(2000));
        QCOMPARE(cancelled->result().code, ErrorCode::Cancelled);
        QVERIFY(executor.shutdown());
    }

    void pageRegistryIsLazyAndOrdersLifecycle()
    {
        PageRegistry registry;
        QWidget firstHost;
        QWidget secondHost;
        QStringList events;
        int firstConstructed = 0;
        int secondConstructed = 0;
        QVERIFY(registry.registerPage({PageId::TaskExecution, QStringLiteral("first"),
                                       [&](QWidget *parent) {
                                           ++firstConstructed;
                                           return new LifecyclePage(QStringLiteral("first"), events, parent);
                                       }}));
        QVERIFY(registry.registerPage({PageId::WorkpieceManager, QStringLiteral("second"),
                                       [&](QWidget *parent) {
                                           ++secondConstructed;
                                           return new LifecyclePage(QStringLiteral("second"), events, parent);
                                       }}));
        QCOMPARE(registry.constructedPageCount(), 0);
        QVERIFY(registry.activate(PageId::TaskExecution, &firstHost));
        QCOMPARE(firstConstructed, 1);
        QCOMPARE(secondConstructed, 0);
        QVERIFY(registry.activate(PageId::TaskExecution, &firstHost));
        QCOMPARE(firstConstructed, 1);
        QVERIFY(registry.activate(PageId::WorkpieceManager, &secondHost));
        QCOMPARE(secondConstructed, 1);
        QCOMPARE(events,
                 QStringList({QStringLiteral("first:activate"),
                              QStringLiteral("first:activate"),
                              QStringLiteral("first:deactivate"),
                              QStringLiteral("second:activate")}));
        QSignalSpy errorSpy(&registry, &PageRegistry::visibleError);
        QVERIFY(!registry.activate(static_cast<PageId>(999), &firstHost));
        QCOMPARE(errorSpy.count(), 1);
    }

    void mainWindowConstructsOnlyVisitedPages()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);
        QCOMPARE(window.pageRegistry().constructedPageCount(), 1);
        QWidget *taskPage = window.pageRegistry().instance(PageId::TaskExecution);
        QVERIFY(taskPage);
        QVERIFY(window.showPage(PageId::WorkpieceManager));
        QCOMPARE(window.pageRegistry().constructedPageCount(), 2);
        QVERIFY(window.showPage(PageId::TaskExecution));
        QCOMPARE(window.pageRegistry().constructedPageCount(), 2);
        QCOMPARE(window.pageRegistry().instance(PageId::TaskExecution), taskPage);
    }

    void mainWindowKeepsNavigationStateExclusive()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);

        auto *task = window.findChild<QToolButton *>(QStringLiteral("taskExecutionAction"));
        auto *workpiece = window.findChild<QToolButton *>(QStringLiteral("workpieceManagerAction"));
        auto *device = window.findChild<QToolButton *>(QStringLiteral("deviceManagementAction"));
        auto *importWorkpiece = window.findChild<QToolButton *>(QStringLiteral("importWorkpieceAction"));
        QVERIFY(task);
        QVERIFY(workpiece);
        QVERIFY(device);
        QVERIFY(importWorkpiece);
        QVERIFY(task->isChecked());
        QVERIFY(!workpiece->isChecked());

        QVERIFY(window.showPage(PageId::WorkpieceManager));
        QVERIFY(!task->isChecked());
        QVERIFY(workpiece->isChecked());
        QVERIFY(!device->isChecked());

        importWorkpiece->click();
        QVERIFY(workpiece->isChecked());
        QCOMPARE(window.pageRegistry().constructedPageCount(), 2);

        QVERIFY(window.showPage(PageId::DeviceManagement));
        QVERIFY(!workpiece->isChecked());
        QVERIFY(device->isChecked());
    }
};

int runFoundationTests(int argc, char **argv)
{
    FoundationTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestFoundation.moc"
