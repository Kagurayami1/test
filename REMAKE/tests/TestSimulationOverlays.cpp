#include "models/AppStatusModel.h"
#include "models/HardwareTypes.h"
#include "pages/task_execution/SimulationController.h"
#include "pages/task_execution/TaskExecutionPage.h"
#include "pages/task_execution/overlays/SimulationOverlayModel.h"
#include "pages/task_execution/overlays/SimulationOverlays.h"
#include "rendering/SimulationViewport.h"
#include "services/AppLogService.h"

#include <QFrame>
#include <QFileInfo>
#include <QLabel>
#include <QPushButton>
#include <QSignalSpy>
#include <QSlider>
#include <QTest>

using namespace newvisi;

namespace {

bool isHitOn(QWidget *expected, QWidget *actual)
{
    return actual == expected || (actual && expected->isAncestorOf(actual));
}

} // namespace

class SimulationOverlayTests : public QObject
{
    Q_OBJECT

private slots:
    void baselineGeometryAndHitTestingMatchLegacyViewport()
    {
        TaskExecutionPage page;
        page.resize(1440, 785);
        page.show();
        QCoreApplication::processEvents();

        auto *host = page.findChild<QFrame *>(QStringLiteral("simulationViewportHost"));
        auto *system = page.findChild<SystemStatusOverlay *>();
        auto *playback = page.findChild<PlaybackOverlay *>();
        auto *axis = page.findChild<ViewAxisOverlay *>();
        auto *fps = page.findChild<FrameRateOverlay *>();
        auto *tcp = page.findChild<TcpTelemetryOverlay *>();
        auto *toggle = page.findChild<QPushButton *>(QStringLiteral("playbackToggleButton"));
        QVERIFY(host);
        QVERIFY(system);
        QVERIFY(playback);
        QVERIFY(axis);
        QVERIFY(fps);
        QVERIFY(tcp);
        QVERIFY(toggle);

        QCOMPARE(system->parentWidget(), host);
        QCOMPARE(playback->parentWidget(), host);
        QCOMPARE(axis->parentWidget(), host);
        QCOMPARE(fps->parentWidget(), host);
        QCOMPARE(tcp->parentWidget(), host);
        QCOMPARE(system->geometry(), QRect(15, 15, 180, 193));
        QCOMPARE(playback->geometry(), QRect(235, 15, 330, 94));
        QCOMPARE(axis->geometry(), QRect(693, 15, 92, 92));
        QCOMPARE(fps->geometry(), QRect(693, 113, 92, 22));
        QCOMPARE(tcp->geometry(), QRect(455, 502, 330, 68));

        QWidget *blankHit = host->childAt(QPoint(400, 300));
        QCOMPARE(blankHit, static_cast<QWidget *>(&page.simulationViewport()));
        QCOMPARE(host->childAt(system->geometry().center()),
                 static_cast<QWidget *>(&page.simulationViewport()));
        QCOMPARE(host->childAt(axis->geometry().center()),
                 static_cast<QWidget *>(&page.simulationViewport()));
        QCOMPARE(host->childAt(fps->geometry().center()),
                 static_cast<QWidget *>(&page.simulationViewport()));
        QCOMPARE(host->childAt(tcp->geometry().center()),
                 static_cast<QWidget *>(&page.simulationViewport()));
        QWidget *toggleHit = host->childAt(toggle->mapTo(host, toggle->rect().center()));
        QVERIFY(isHitOn(toggle, toggleHit));
    }

    void playbackUsesOneStateButtonAndReportsUnavailableActions()
    {
        AppLogService log;
        AppStatusModel status(log);
        TaskExecutionPage page(status, log);
        page.resize(1440, 785);
        page.show();
        QCoreApplication::processEvents();

        auto *toggle = page.findChild<QPushButton *>(QStringLiteral("playbackToggleButton"));
        auto *backward = page.findChild<QPushButton *>(QStringLiteral("stepBackwardButton"));
        auto *forward = page.findChild<QPushButton *>(QStringLiteral("stepForwardButton"));
        auto *availability = page.findChild<QLabel *>(QStringLiteral("stepAvailabilityLabel"));
        QVERIFY(toggle);
        QVERIFY(backward);
        QVERIFY(forward);
        QVERIFY(availability);
        QCOMPARE(page.findChildren<QPushButton *>(QStringLiteral("playbackToggleButton")).size(), 1);
        QCOMPARE(toggle->text(), QStringLiteral(">"));
        QCOMPARE(toggle->property("running").toBool(), false);

        QTest::mouseClick(toggle, Qt::LeftButton);
        QVERIFY(page.overlayModel().actionFeedback().contains(QStringLiteral("播放失败")));
        QCOMPARE(toggle->text(), QStringLiteral(">"));

        QCOMPARE(availability->text(), QStringLiteral("步退/步进：未接入"));
        QVERIFY(backward->toolTip().contains(QStringLiteral("未接入")));
        QVERIFY(forward->toolTip().contains(QStringLiteral("未接入")));
        QTest::mouseClick(backward, Qt::LeftButton);
        QCOMPARE(page.overlayModel().actionFeedback(), QStringLiteral("步退未接入"));
        QTest::mouseClick(forward, Qt::LeftButton);
        QCOMPARE(page.overlayModel().actionFeedback(), QStringLiteral("步进未接入"));
        const QVector<AppLogEntry> entries = log.entries();
        QVERIFY(!entries.isEmpty());
        QCOMPARE(entries.constLast().level, LogLevel::Warning);
        QCOMPARE(entries.constLast().category, QStringLiteral("simulation"));
        QCOMPARE(entries.constLast().message, QStringLiteral("步进未接入"));
    }

    void sliderValueMovesDuringDragWithoutChangingRowWidth()
    {
        TaskExecutionPage page;
        page.resize(1440, 785);
        page.show();
        QCoreApplication::processEvents();

        auto *control = page.findChild<SimulationSpeedControl *>(
            QStringLiteral("simulationSpeedControl"));
        QVERIFY(control);
        QSlider *slider = control->slider();
        QVERIFY(slider);
        const int widthBefore = control->width();
        QCOMPARE(control->valueLabelPosition().x(), control->idleValueLabelX());

        QVERIFY(QMetaObject::invokeMethod(slider, "sliderPressed", Qt::DirectConnection));
        control->setValue(5);
        QVERIFY(control->isDragging());
        QCOMPARE(control->width(), widthBefore);
        QVERIFY(control->valueLabelPosition().x() >= slider->x());
        QVERIFY(control->valueLabelPosition().x() < control->idleValueLabelX());

        QVERIFY(QMetaObject::invokeMethod(slider, "sliderReleased", Qt::DirectConnection));
        QVERIFY(!control->isDragging());
        QCOMPARE(control->width(), widthBefore);
        QCOMPARE(control->valueLabelPosition().x(), control->idleValueLabelX());
    }

    void viewAxisTracksPublishedCameraOrientation()
    {
        TaskExecutionPage page;
        auto *axis = page.findChild<ViewAxisOverlay *>();
        QVERIFY(axis);
        QCOMPARE(axis->orientationText(), QStringLiteral("135° / -22°"));

        QVERIFY(QMetaObject::invokeMethod(
            &page.simulationController(), "cameraOrientationChanged", Qt::DirectConnection,
            Q_ARG(double, -45.0), Q_ARG(double, 30.0)));
        QCOMPARE(axis->azimuth(), -45.0);
        QCOMPARE(axis->elevation(), 30.0);
        QCOMPARE(axis->orientationText(), QStringLiteral("315° / 30°"));
    }

    void frameRateUsesRenderedFrameSamplesAndResetsWhenViewportIsInactive()
    {
        TaskExecutionPage page;
        auto *fps = page.findChild<FrameRateOverlay *>();
        auto *text = page.findChild<QLabel *>(QStringLiteral("framesPerSecondText"));
        QVERIFY(fps);
        QVERIFY(text);
        QCOMPARE(text->text(), QStringLiteral("FPS: --"));

        page.overlayModel().setViewportActive(true);
        for (quint64 frame = 1; frame <= 47; ++frame) {
            QVERIFY(QMetaObject::invokeMethod(
                &page.simulationViewport(), "frameRendered", Qt::DirectConnection,
                Q_ARG(quint64, frame)));
        }
        QVERIFY(QMetaObject::invokeMethod(
            &page.overlayModel(), "sampleFramesPerSecond", Qt::DirectConnection));
        QCOMPARE(page.overlayModel().framesPerSecond(), 47);
        QCOMPARE(text->text(), QStringLiteral("FPS: 47"));

        QVERIFY(QMetaObject::invokeMethod(
            &page.overlayModel(), "sampleFramesPerSecond", Qt::DirectConnection));
        QCOMPARE(page.overlayModel().framesPerSecond(), 0);
        QCOMPARE(text->text(), QStringLiteral("FPS: 0"));

        page.overlayModel().setViewportActive(false);
        QCOMPARE(page.overlayModel().framesPerSecond(), -1);
        QCOMPARE(text->text(), QStringLiteral("FPS: --"));
    }

    void tcpOverlayUsesSharedTelemetryModesWithoutFakeZeroes()
    {
        AppLogService log;
        AppStatusModel status(log);
        TaskExecutionPage page(status, log);
        auto *tcp = page.findChild<QLabel *>(QStringLiteral("tcpTelemetryText"));
        auto *electric = page.findChild<QLabel *>(QStringLiteral("electricTelemetryText"));
        auto *source = page.findChild<QLabel *>(QStringLiteral("telemetrySourceText"));
        auto *robot = page.findChild<QLabel *>(QStringLiteral("robotStatusValue"));
        QVERIFY(tcp);
        QVERIFY(electric);
        QVERIFY(source);
        QVERIFY(robot);
        QVERIFY(tcp->toolTip().contains(QStringLiteral("X: --")));
        QVERIFY(electric->text().contains(QStringLiteral("-- A")));
        QCOMPARE(source->text(), QStringLiteral("未接入"));
        QCOMPARE(robot->text(), QStringLiteral("未接入"));

        TelemetrySnapshot snapshot;
        snapshot.tcp = Pose6{1.25, -2.5, 3.75, 4.0, 5.0, 6.0};
        status.setDemoTelemetry(snapshot, 220.0, 24.0, QStringLiteral("仿真就绪"));
        QCOMPARE(page.overlayModel().tcpText(),
                 QStringLiteral("TCP X: 1.250 Y: -2.500 Z: 3.750 Rx: 4.00 Ry: 5.00 Rz: 6.00"));
        QCOMPARE(electric->text(), QStringLiteral("电流: 220 A | 电压: 24.0 V"));
        QCOMPARE(source->text(), QStringLiteral("演示"));

        status.setTelemetryDisconnected();
        QVERIFY(page.overlayModel().tcpText().contains(QStringLiteral("X: --")));
        QVERIFY(electric->text().contains(QStringLiteral("-- A")));
        QCOMPARE(source->text(), QStringLiteral("断连"));
    }

    void overlaysKeepTheirInstancesAndAnchorsAcrossResize()
    {
        TaskExecutionPage page;
        page.resize(1440, 785);
        page.show();
        QCoreApplication::processEvents();
        auto *playback = page.findChild<PlaybackOverlay *>();
        auto *axis = page.findChild<ViewAxisOverlay *>();
        auto *fps = page.findChild<FrameRateOverlay *>();
        QVERIFY(playback);
        QVERIFY(axis);
        QVERIFY(fps);

        page.resize(1200, 700);
        QCoreApplication::processEvents();
        auto *host = page.findChild<QFrame *>(QStringLiteral("simulationViewportHost"));
        QVERIFY(host);
        QCOMPARE(page.findChildren<PlaybackOverlay *>().size(), 1);
        QCOMPARE(page.findChildren<ViewAxisOverlay *>().size(), 1);
        QCOMPARE(page.findChildren<FrameRateOverlay *>().size(), 1);
        QCOMPARE(playback->x(), (host->width() - playback->width()) / 2);
        QCOMPARE(axis->x(), host->width() - 15 - axis->width());
        QCOMPARE(fps->x(), host->width() - 15 - fps->width());
        QCOMPARE(playback->y(), 15);
        QCOMPARE(axis->y(), 15);
        QCOMPARE(fps->y(), axis->geometry().bottom() + 7);
    }

    void playbackButtonControlsLoadedRuntimeWhenAvailable()
    {
        const QString assetRoot = qEnvironmentVariable("NEWVISI_SIMULATION_ASSET_ROOT").trimmed();
        const QString libraryPath = qEnvironmentVariable("NEWVISI_MUJOCO_LIBRARY").trimmed();
        if (assetRoot.isEmpty() || !QDir(assetRoot).exists()
            || libraryPath.isEmpty() || !QFileInfo(libraryPath).isFile()) {
            QSKIP("Real MuJoCo assets and library are not configured");
        }

        TaskExecutionPage page;
        page.resize(1440, 785);
        page.show();
        QVERIFY(page.onPageActivated());
        QTRY_VERIFY_WITH_TIMEOUT(
            page.simulationController().state() != SimulationController::State::Unloaded
                && page.simulationController().state() != SimulationController::State::Loading,
            15000);
        QVERIFY2(page.simulationController().state() == SimulationController::State::Paused,
                 qPrintable(page.simulationController().lastError()));

        auto *toggle = page.findChild<QPushButton *>(QStringLiteral("playbackToggleButton"));
        auto *reset = page.findChild<QPushButton *>(QStringLiteral("resetSimulationButton"));
        auto *axis = page.findChild<ViewAxisOverlay *>();
        QVERIFY(toggle);
        QVERIFY(reset);
        QVERIFY(axis);
        QCOMPARE(toggle->text(), QStringLiteral(">"));
        QTest::mouseClick(toggle, Qt::LeftButton);
        QCOMPARE(page.simulationController().state(), SimulationController::State::Running);
        QCOMPARE(toggle->text(), QStringLiteral("II"));
        QTest::mouseClick(toggle, Qt::LeftButton);
        QCOMPARE(page.simulationController().state(), SimulationController::State::Paused);
        QCOMPARE(toggle->text(), QStringLiteral(">"));

        page.simulationController().setCameraOrientation(90.0, -30.0);
        QTRY_COMPARE(axis->orientationText(), QStringLiteral("90° / -30°"));
        QTest::mouseClick(reset, Qt::LeftButton);
        QCOMPARE(page.simulationController().state(), SimulationController::State::Paused);
        page.onPageDeactivated();
    }
};

int runSimulationOverlayTests(int argc, char **argv)
{
    SimulationOverlayTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestSimulationOverlays.moc"
