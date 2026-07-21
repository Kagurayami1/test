#include "pages/task_execution/monitor/AlarmModel.h"
#include "pages/task_execution/monitor/BottomMonitorPanel.h"
#include "pages/task_execution/monitor/IoStateModel.h"
#include "pages/task_execution/monitor/LogModel.h"
#include "services/AppLogService.h"
#include "services/RuntimeEventStore.h"

#include <QElapsedTimer>
#include <QFrame>
#include <QFuture>
#include <QLabel>
#include <QListView>
#include <QPushButton>
#include <QSortFilterProxyModel>
#include <QStackedWidget>
#include <QTest>
#include <QTimer>
#include <QtConcurrent>

#include <algorithm>

using namespace newvisi;

class BottomMonitorTests : public QObject
{
    Q_OBJECT

private slots:
    void legacyLayoutAndAllThreeTabsAreModelBacked()
    {
        AppLogService log;
        RuntimeEventStore events;
        BottomMonitorPanel panel(log, events);
        panel.resize(800, 200);
        panel.show();
        QCoreApplication::processEvents();

        auto *header = panel.findChild<QFrame *>(QStringLiteral("monitorTabHeader"));
        auto *overview = panel.findChild<QFrame *>(QStringLiteral("ioOverviewPanel"));
        auto *stack = panel.findChild<QStackedWidget *>(QStringLiteral("monitorStack"));
        auto *logButton = panel.findChild<QPushButton *>(QStringLiteral("logTabButton"));
        auto *alarmButton = panel.findChild<QPushButton *>(QStringLiteral("alarmTabButton"));
        auto *ioButton = panel.findChild<QPushButton *>(QStringLiteral("ioTabButton"));
        auto *logView = panel.findChild<QListView *>(QStringLiteral("logListView"));
        auto *alarmView = panel.findChild<QListView *>(QStringLiteral("alarmListView"));
        auto *ioView = panel.findChild<QListView *>(QStringLiteral("ioDetailListView"));
        auto *inputView = panel.findChild<QListView *>(QStringLiteral("inputIoListView"));
        auto *outputView = panel.findChild<QListView *>(QStringLiteral("outputIoListView"));
        QVERIFY(header);
        QVERIFY(overview);
        QVERIFY(stack);
        QVERIFY(logButton);
        QVERIFY(alarmButton);
        QVERIFY(ioButton);
        QVERIFY(logView);
        QVERIFY(alarmView);
        QVERIFY(ioView);
        QVERIFY(inputView);
        QVERIFY(outputView);
        QCOMPARE(panel.height(), 200);
        QCOMPARE(header->height(), 31);
        QCOMPARE(overview->width(), 350);
        QCOMPARE(logButton->text(), QStringLiteral("运行日志"));
        QCOMPARE(alarmButton->text(), QStringLiteral("报警信息"));
        QCOMPARE(ioButton->text(), QStringLiteral("IO状态监控"));
        QCOMPARE(logButton->size(), QSize(96, 31));
        QCOMPARE(alarmButton->size(), QSize(96, 31));
        QCOMPARE(ioButton->size(), QSize(96, 31));
        QCOMPARE(logView->model(), &panel.logModel());
        QCOMPARE(alarmView->model(), &panel.alarmModel());
        QCOMPARE(ioView->model(), &panel.ioStateModel());
        QCOMPARE(panel.ioStateModel().rowCount(), 16);

        auto *inputProxy = qobject_cast<QSortFilterProxyModel *>(inputView->model());
        auto *outputProxy = qobject_cast<QSortFilterProxyModel *>(outputView->model());
        QVERIFY(inputProxy);
        QVERIFY(outputProxy);
        QCOMPARE(inputProxy->sourceModel(), &panel.ioStateModel());
        QCOMPARE(outputProxy->sourceModel(), &panel.ioStateModel());
        QCOMPARE(inputProxy->rowCount(), 8);
        QCOMPARE(outputProxy->rowCount(), 8);

        QTest::mouseClick(alarmButton, Qt::LeftButton);
        QCOMPARE(panel.currentTab(), 1);
        QTest::mouseClick(ioButton, Qt::LeftButton);
        QCOMPARE(panel.currentTab(), 2);
        QTest::mouseClick(logButton, Qt::LeftButton);
        QCOMPARE(panel.currentTab(), 0);
    }

    void narrowIoOverviewKeepsAllChannelsInsideTheViewport()
    {
        AppLogService log;
        RuntimeEventStore events;
        BottomMonitorPanel panel(log, events);
        panel.resize(760, 200);
        panel.show();
        QCoreApplication::processEvents();

        auto *overview = panel.findChild<QFrame *>(QStringLiteral("ioOverviewPanel"));
        auto *inputView = panel.findChild<QListView *>(QStringLiteral("inputIoListView"));
        auto *outputView = panel.findChild<QListView *>(QStringLiteral("outputIoListView"));
        QVERIFY(overview);
        QVERIFY(inputView);
        QVERIFY(outputView);

        overview->setMaximumWidth(320);
        panel.resize(620, 200);
        QCoreApplication::processEvents();
        QVERIFY(overview->width() <= 320);
        QVERIFY(overview->width() < 350);

        const auto verifyEveryChannelFits = [](QListView *view) {
            QCOMPARE(view->model()->rowCount(), 8);
            QVERIFY(view->gridSize().width() * view->model()->rowCount()
                    <= view->viewport()->width());

            const QRect lastChannelRect = view->visualRect(view->model()->index(7, 0));
            QVERIFY(lastChannelRect.isValid());
            QVERIFY(view->viewport()->rect().contains(lastChannelRect.topLeft()));
            QVERIFY(view->viewport()->rect().contains(lastChannelRect.bottomRight()));
        };

        verifyEveryChannelFits(inputView);
        verifyEveryChannelFits(outputView);
    }

    void emptyDisconnectedAndRecoveredStatesStayExplicit()
    {
        AppLogService log;
        RuntimeEventStore events;
        BottomMonitorPanel panel(log, events);
        panel.show();
        QCoreApplication::processEvents();

        QCOMPARE(panel.logModel().rowCount(), 0);
        QCOMPARE(panel.alarmModel().rowCount(), 0);
        QCOMPARE(panel.ioStateModel().rowCount(), 16);
        QVERIFY(!panel.ioStateModel()
                     .data(panel.ioStateModel().index(0, 0),
                           IoStateModel::AvailableRole).toBool());
        auto *connection = panel.findChild<QLabel *>(QStringLiteral("ioConnectionLabel"));
        auto *logEmpty = panel.findChild<QLabel *>(QStringLiteral("logEmptyLabel"));
        auto *alarmEmpty = panel.findChild<QLabel *>(QStringLiteral("alarmEmptyLabel"));
        QVERIFY(connection);
        QVERIFY(logEmpty);
        QVERIFY(alarmEmpty);
        QVERIFY(logEmpty->isVisible());
        QVERIFY(!alarmEmpty->isHidden());
        QVERIFY(connection->text().contains(QStringLiteral("未接入")));

        events.setConnectionState(ConnectionState::Connected);
        panel.refreshNow();
        QVERIFY(connection->text().contains(QStringLiteral("暂无数据")));
        QVERIFY(!panel.ioStateModel()
                     .data(panel.ioStateModel().index(0, 0),
                           IoStateModel::AvailableRole).toBool());

        IoSnapshot first;
        first.timestamp = QDateTime::currentDateTime();
        first.digitalInputs = {true, true, true, false, true, false, false, false};
        first.digitalOutputs = {false, false, false, false, false, false, false, false};
        events.updateIo(first);
        events.setConnectionState(ConnectionState::Connected);
        events.appendAlarm({QDateTime::currentDateTime(), QStringLiteral("WELD-01"),
                            QStringLiteral("焊机状态异常"),
                            QStringLiteral("warning"), true});
        panel.activate();
        QCOMPARE(panel.alarmModel().rowCount(), 1);
        QVERIFY(panel.ioStateModel()
                    .data(panel.ioStateModel().index(0, 0),
                          IoStateModel::AvailableRole).toBool());
        QVERIFY(panel.ioStateModel()
                    .data(panel.ioStateModel().index(0, 0),
                          IoStateModel::ValueRole).toBool());
        QVERIFY(connection->text().contains(QStringLiteral("已连接")));

        events.setConnectionState(ConnectionState::Disconnected,
                                  QStringLiteral("机器人 IO 连接已断开"));
        panel.refreshNow();
        QVERIFY(!panel.ioStateModel()
                     .data(panel.ioStateModel().index(0, 0),
                           IoStateModel::AvailableRole).toBool());
        QVERIFY(connection->text().contains(QStringLiteral("已断开")));

        IoSnapshot recovered = first;
        recovered.digitalInputs[0] = false;
        recovered.digitalOutputs[0] = true;
        events.updateIo(recovered);
        events.setConnectionState(ConnectionState::Connected,
                                  QStringLiteral("IO 已恢复"));
        panel.refreshNow();
        QVERIFY(panel.ioStateModel()
                    .data(panel.ioStateModel().index(0, 0),
                          IoStateModel::AvailableRole).toBool());
        QVERIFY(!panel.ioStateModel()
                     .data(panel.ioStateModel().index(0, 0),
                           IoStateModel::ValueRole).toBool());
        QVERIFY(panel.ioStateModel()
                    .data(panel.ioStateModel().index(8, 0),
                          IoStateModel::ValueRole).toBool());
        QVERIFY(connection->text().contains(QStringLiteral("已恢复")));
        panel.deactivate();
    }

    void deactivationStopsSnapshotPollingUntilTheNextActivation()
    {
        AppLogService log;
        RuntimeEventStore events;
        BottomMonitorPanel panel(log, events);
        panel.activate();
        QVERIFY(panel.isRefreshActive());

        IoSnapshot initial;
        initial.digitalInputs = {false};
        events.updateIo(initial);
        events.setConnectionState(ConnectionState::Connected);
        panel.refreshNow();
        QVERIFY(!panel.ioStateModel()
                     .data(panel.ioStateModel().index(0, 0),
                           IoStateModel::ValueRole).toBool());

        panel.deactivate();
        QVERIFY(!panel.isRefreshActive());
        const int stoppedAt = panel.refreshCount();
        IoSnapshot changed;
        changed.digitalInputs = {true};
        events.updateIo(changed);
        QTest::qWait(350);
        QCOMPARE(panel.refreshCount(), stoppedAt);
        QVERIFY(!panel.ioStateModel()
                     .data(panel.ioStateModel().index(0, 0),
                           IoStateModel::ValueRole).toBool());

        panel.activate();
        QVERIFY(panel.ioStateModel()
                    .data(panel.ioStateModel().index(0, 0),
                          IoStateModel::ValueRole).toBool());
        panel.deactivate();
    }

    void highFrequencyWorkerLogsAreBatchedCappedAndKeepTheUiResponsive()
    {
        AppLogService log;
        LogModel model(log, 128);
        int heartbeats = 0;
        QTimer heartbeat;
        heartbeat.setInterval(0);
        connect(&heartbeat, &QTimer::timeout, this, [&heartbeats] { ++heartbeats; });
        heartbeat.start();

        QVector<QFuture<void>> bursts;
        for (int worker = 0; worker < 4; ++worker) {
            bursts.append(QtConcurrent::run([&log, worker] {
                for (int index = 0; index < 1250; ++index) {
                    log.append(index % 7 == 0 ? LogLevel::Warning : LogLevel::Info,
                               QStringLiteral("burst-%1-%2").arg(worker).arg(index),
                               QStringLiteral("stress"));
                }
            }));
        }
        QElapsedTimer deadline;
        deadline.start();
        const auto allFinished = [&bursts] {
            return std::all_of(bursts.cbegin(), bursts.cend(),
                               [](const QFuture<void> &future) {
                                   return future.isFinished();
                               });
        };
        while (!allFinished() && deadline.elapsed() < 5000) {
            QCoreApplication::processEvents();
            QTest::qWait(1);
        }
        QVERIFY2(allFinished(), "worker log burst timed out");
        for (QFuture<void> &burst : bursts) burst.waitForFinished();
        log.append(LogLevel::Info, QStringLiteral("burst-final"),
                   QStringLiteral("stress"));
        QTRY_COMPARE_WITH_TIMEOUT(model.rowCount(), 128, 3000);
        QVERIFY(heartbeats > 0);
        QCOMPARE(model.capacity(), 128);
        QTRY_COMPARE_WITH_TIMEOUT(
            model.data(model.index(model.rowCount() - 1, 0),
                       LogModel::MessageRole).toString(),
            QStringLiteral("burst-final"), 3000);
        const QModelIndex last = model.index(model.rowCount() - 1, 0);
        QVERIFY(model.data(last, LogModel::TimestampRole).toDateTime().isValid());
        QVERIFY(model.data(last, LogModel::LineRole).toString()
                    .contains(QStringLiteral("[INFO] burst-final")));
        heartbeat.stop();
    }
};

int runBottomMonitorTests(int argc, char **argv)
{
    BottomMonitorTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestBottomMonitor.moc"
