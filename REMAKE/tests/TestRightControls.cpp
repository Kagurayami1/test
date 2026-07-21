#include "models/ExecutionTypes.h"
#include "pages/task_execution/TaskExecutionController.h"
#include "pages/task_execution/TaskExecutionPage.h"
#include "pages/task_execution/controls/AxisMonitorModel.h"
#include "pages/task_execution/controls/RightControlSidebar.h"
#include "pages/task_execution/monitor/BottomMonitorPanel.h"
#include "services/AppLogService.h"

#include <QAbstractButton>
#include <QCheckBox>
#include <QDoubleSpinBox>
#include <QFocusEvent>
#include <QLabel>
#include <QScrollArea>
#include <QScrollBar>
#include <QSignalSpy>
#include <QTableView>
#include <QTest>
#include <QThread>
#include <QToolButton>
#include <atomic>
#include <algorithm>

using namespace newvisi;

namespace {

template<typename T>
T *requiredChild(QObject &root, const char *name)
{
    T *child = root.findChild<T *>(QString::fromLatin1(name));
    Q_ASSERT(child);
    return child;
}

} // namespace

class RightControlTests : public QObject
{
    Q_OBJECT

private slots:
    void sidebarMatchesLegacyOrderScrollCollapseAndSafeDefaults()
    {
        TaskExecutionPage page;
        page.resize(1440, 785);
        page.show();
        QVERIFY(page.onPageActivated());
        QCoreApplication::processEvents();

        RightControlSidebar &sidebar = page.rightControlSidebar();
        QCOMPARE(sidebar.width(), 320);
        const QList<QToolButton *> headers = sidebar.sectionHeaders();
        QCOMPARE(headers.size(), 7);
        QCOMPARE(headers.at(0)->text(), QStringLiteral("相机控制"));
        QCOMPARE(headers.at(1)->text(), QStringLiteral("仿真模型"));
        QCOMPARE(headers.at(2)->text(), QStringLiteral("仿真关节测试"));
        QCOMPARE(headers.at(3)->text(), QStringLiteral("执行控制"));
        QCOMPARE(headers.at(4)->text(), QStringLiteral("焊接参数"));
        QCOMPARE(headers.at(5)->text(), QStringLiteral("轴点动"));
        QCOMPARE(headers.at(6)->text(), QStringLiteral("轴监控"));
        for (QToolButton *header : headers) QVERIFY(header->isChecked());

        auto *scroll = requiredChild<QScrollArea>(sidebar, "rightControlScrollArea");
        QTRY_VERIFY(scroll->verticalScrollBar()->maximum() > 0);
        QWidget *cameraBody = requiredChild<QWidget>(sidebar, "cameraSectionBody");
        const int expandedHeight = scroll->widget()->minimumSizeHint().height();
        headers.first()->setChecked(false);
        QCoreApplication::processEvents();
        QVERIFY(!cameraBody->isVisible());
        QVERIFY(!sidebar.isSectionExpanded(QStringLiteral("cameraSectionHeader")));
        QVERIFY(scroll->widget()->minimumSizeHint().height() < expandedHeight);
        headers.first()->setChecked(true);
        QCoreApplication::processEvents();
        QVERIFY(cameraBody->isVisible());

        QVERIFY(!requiredChild<QAbstractButton>(sidebar, "capturePointCloudButton")->isEnabled());
        QVERIFY(!requiredChild<QAbstractButton>(sidebar, "startTaskButton")->isEnabled());
        QVERIFY(!requiredChild<QCheckBox>(sidebar, "jointMirrorCheck")->isEnabled());
        QVERIFY(!requiredChild<QCheckBox>(sidebar, "tcpMirrorCheck")->isEnabled());
        QVERIFY(!requiredChild<QDoubleSpinBox>(sidebar, "weldingCurrentSpin")->isEnabled());
        QCOMPARE(requiredChild<QDoubleSpinBox>(sidebar, "weldingCurrentSpin")->value(), 220.0);
        QCOMPARE(requiredChild<QDoubleSpinBox>(sidebar, "weldingVoltageSpin")->value(), 24.0);
        QCOMPARE(requiredChild<QDoubleSpinBox>(sidebar, "weldingSpeedSpin")->value(), 8.0);
        QCOMPARE(requiredChild<QDoubleSpinBox>(sidebar, "weaveAmplitudeSpin")->value(), 2.0);

        int jogButtonCount = 0;
        for (QAbstractButton *button : sidebar.findChildren<QAbstractButton *>()) {
            if (button->objectName().startsWith(QStringLiteral("jog"))
                && (button->objectName().endsWith(QStringLiteral("MinusButton"))
                    || button->objectName().endsWith(QStringLiteral("PlusButton")))) {
                ++jogButtonCount;
                QVERIFY(!button->isEnabled());
            }
        }
        QCOMPARE(jogButtonCount, 16);
        AxisMonitorModel &axisModel = page.taskExecutionController().axisMonitorModel();
        QCOMPARE(axisModel.rowCount(), 3);
        QCOMPARE(axisModel.data(axisModel.index(0, AxisMonitorModel::AxisColumn)).toString(),
                 QStringLiteral("J1"));
        QCOMPARE(axisModel.data(axisModel.index(0, AxisMonitorModel::CoordinateColumn)).toString(),
                 QStringLiteral("--"));
        QVERIFY(requiredChild<QLabel>(sidebar, "axisJogStatusLabel")
                    ->text().contains(QStringLiteral("未接入")));
        page.onPageDeactivated();
    }

    void actionStateMachineRejectsRepeatsAndHandlesPauseStopTimeoutDisconnect()
    {
        TaskExecutionPage page;
        QVERIFY(page.onPageActivated());
        TaskExecutionController &controller = page.taskExecutionController();

        QVERIFY(controller.startDemoTask(500, 1000));
        QCOMPARE(controller.executionState(), ExecutionState::Running);
        QCOMPARE(controller.executionMode(), TaskExecutionController::ExecutionMode::Demo);
        const OperationResult duplicate = controller.startDemoTask(50, 1000);
        QVERIFY(!duplicate);
        QCOMPARE(duplicate.code, ErrorCode::Busy);

        QVERIFY(controller.pauseExecution());
        QCOMPARE(controller.executionState(), ExecutionState::Paused);
        QVERIFY(controller.resumeExecution());
        QCOMPARE(controller.executionState(), ExecutionState::Running);
        QVERIFY(controller.stopExecution());
        QCOMPARE(controller.executionState(), ExecutionState::Completed);

        QVERIFY(controller.startDemoTask(20, 500));
        QTRY_COMPARE_WITH_TIMEOUT(controller.executionState(), ExecutionState::Completed, 1000);
        QVERIFY(controller.startDemoTask(300, 20));
        QTRY_COMPARE_WITH_TIMEOUT(controller.executionState(), ExecutionState::Failed, 1000);
        QCOMPARE(controller.lastResult().code, ErrorCode::Timeout);

        QVERIFY(controller.notifyDisconnected());
        QCOMPARE(controller.executionState(), ExecutionState::Disconnected);
        const OperationResult disconnectedStart = controller.startDemoTask(20, 500);
        QVERIFY(!disconnectedStart);
        QCOMPARE(disconnectedStart.code, ErrorCode::NotConnected);
        QVERIFY(controller.reconnect());
        QCOMPARE(controller.executionState(), ExecutionState::Idle);

        QVERIFY(controller.startDemoTask(500, 1000));
        page.onPageDeactivated();
        QCOMPARE(controller.executionState(), ExecutionState::Completed);
        QVERIFY(!controller.isActive());
    }

    void captureStateMachineCoversSuccessOverlayRepeatCancelAndTimeout()
    {
        TaskExecutionPage page;
        QVERIFY(page.onPageActivated());
        TaskExecutionController &controller = page.taskExecutionController();
        QSignalSpy overlaySpy(&controller, &TaskExecutionController::captureOverlayChanged);

        controller.setCameraCaptureOperation([](const CancellationToken &token) {
            for (int index = 0; index < 10; ++index) {
                if (token.isCancellationRequested()) {
                    return OperationResult::failure(ErrorCode::Cancelled,
                                                    QStringLiteral("采集已取消"));
                }
                QThread::msleep(2);
            }
            return OperationResult::success();
        });
        QVERIFY(controller.capturePointCloud(true, 1000));
        const OperationResult duplicate = controller.capturePointCloud(true, 1000);
        QVERIFY(!duplicate);
        QCOMPARE(duplicate.code, ErrorCode::Busy);
        QTRY_COMPARE_WITH_TIMEOUT(controller.captureState(),
                                  TaskExecutionController::CaptureState::OverlayVisible,
                                  1000);
        QCOMPARE(overlaySpy.count(), 1);
        QVERIFY(controller.canOpenCaptureResult());
        QVERIFY(controller.canClearCaptureOverlay());
        QVERIFY(controller.setCaptureOverlayVisible(false));
        QCOMPARE(controller.captureState(), TaskExecutionController::CaptureState::Ready);

        controller.setCameraCaptureOperation([](const CancellationToken &token) {
            for (int index = 0; index < 200; ++index) {
                if (token.isCancellationRequested()) {
                    return OperationResult::failure(ErrorCode::Cancelled,
                                                    QStringLiteral("采集已取消"));
                }
                QThread::msleep(2);
            }
            return OperationResult::success();
        });
        QVERIFY(controller.capturePointCloud(false, 20));
        QTRY_COMPARE_WITH_TIMEOUT(controller.captureState(),
                                  TaskExecutionController::CaptureState::Failed,
                                  1000);
        QCOMPARE(controller.lastResult().code, ErrorCode::Timeout);

        QVERIFY(controller.capturePointCloud(false, 1000));
        controller.cancelCameraCapture(QStringLiteral("测试取消"));
        QTRY_COMPARE_WITH_TIMEOUT(controller.captureState(),
                                  TaskExecutionController::CaptureState::Idle,
                                  1000);
        QCOMPARE(controller.lastResult().code, ErrorCode::Cancelled);
        page.onPageDeactivated();
    }

    void jogAlwaysStopsOnReleaseDeactivateAndEmergencyStop()
    {
        TaskExecutionPage page;
        QVERIFY(page.onPageActivated());
        TaskExecutionController &controller = page.taskExecutionController();
        int starts = 0;
        int stops = 0;
        controller.setJogOperations(
            [&starts](const QString &, int) {
                ++starts;
                return OperationResult::success();
            },
            [&stops] {
                ++stops;
                return OperationResult::success();
            });

        QVERIFY(controller.beginJog(QStringLiteral("W.X"), 1));
        QCOMPARE(starts, 1);
        QCOMPARE(controller.activeJogAxis(), QStringLiteral("W.X"));
        const OperationResult duplicate = controller.beginJog(QStringLiteral("W.Y"), -1);
        QVERIFY(!duplicate);
        QCOMPARE(duplicate.code, ErrorCode::Busy);
        QVERIFY(controller.endJog(QStringLiteral("按钮释放")));
        QCOMPARE(stops, 1);
        QVERIFY(controller.activeJogAxis().isEmpty());

        QVERIFY(controller.beginJog(QStringLiteral("W.Z"), -1));
        controller.emergencyStop();
        QCOMPARE(stops, 2);
        QAbstractButton *jogButton = requiredChild<QAbstractButton>(
            page.rightControlSidebar(), "jogWxPlusButton");
        QTest::mousePress(jogButton, Qt::LeftButton);
        QCOMPARE(controller.activeJogAxis(), QStringLiteral("W.X"));
        QFocusEvent focusOut(QEvent::FocusOut);
        QCoreApplication::sendEvent(jogButton, &focusOut);
        QCOMPARE(stops, 3);
        QVERIFY(controller.activeJogAxis().isEmpty());
        QVERIFY(controller.beginJog(QStringLiteral("G.X"), 1));
        page.onPageDeactivated();
        QCOMPARE(stops, 4);
        QVERIFY(controller.activeJogAxis().isEmpty());
    }

    void closingPageCancelsInFlightCaptureAndLogsEveryResult()
    {
        std::atomic_bool captureStarted{false};
        std::atomic_bool cancellationObserved{false};
        QVector<AppLogEntry> entries;
        {
            TaskExecutionPage page;
            QVERIFY(page.onPageActivated());
            TaskExecutionController &controller = page.taskExecutionController();
            controller.setCameraCaptureOperation(
                [&captureStarted, &cancellationObserved](const CancellationToken &token) {
                    captureStarted.store(true);
                    for (int index = 0; index < 1000; ++index) {
                        if (token.isCancellationRequested()) {
                            cancellationObserved.store(true);
                            return OperationResult::failure(ErrorCode::Cancelled,
                                                            QStringLiteral("关闭取消"));
                        }
                        QThread::msleep(1);
                    }
                    return OperationResult::success();
                });
            QVERIFY(controller.capturePointCloud(false, 5000));
            QTRY_VERIFY_WITH_TIMEOUT(captureStarted.load(), 1000);
            QVERIFY(!controller.startRealTask());
            entries = page.bottomMonitor().logService().entries();
            QVERIFY(std::any_of(entries.cbegin(), entries.cend(), [](const AppLogEntry &entry) {
                return entry.category == QStringLiteral("task-execution")
                    && entry.message.contains(QStringLiteral("真实任务"));
            }));
        }
        QVERIFY(cancellationObserved.load());
    }
};

int runRightControlTests(int argc, char **argv)
{
    RightControlTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestRightControls.moc"
