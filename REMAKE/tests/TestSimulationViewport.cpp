#include "pages/task_execution/SimulationController.h"
#include "pages/task_execution/SimulationModelListModel.h"
#include "pages/task_execution/TaskExecutionPage.h"
#include "rendering/MujocoRuntime.h"
#include "rendering/OpenGlSurfaceFormat.h"
#include "rendering/SimulationModelService.h"
#include "rendering/SimulationViewport.h"

#include <QApplication>
#include <QCoreApplication>
#include <QFile>
#include <QFileInfo>
#include <QFrame>
#include <QGuiApplication>
#include <QImage>
#include <QLayout>
#include <QOpenGLContext>
#include <QSignalSpy>
#include <QSurfaceFormat>
#include <QTemporaryDir>
#include <QTest>

#include <cmath>
#include <utility>

using namespace newvisi;

namespace {

class ScopedEnvironmentVariable
{
public:
    explicit ScopedEnvironmentVariable(QByteArray name)
        : m_name(std::move(name))
        , m_wasSet(qEnvironmentVariableIsSet(m_name.constData()))
        , m_previous(qgetenv(m_name.constData()))
    {
    }

    ~ScopedEnvironmentVariable()
    {
        if (m_wasSet) {
            qputenv(m_name.constData(), m_previous);
        } else {
            qunsetenv(m_name.constData());
        }
    }

    void set(const QByteArray &value) { qputenv(m_name.constData(), value); }

private:
    QByteArray m_name;
    bool m_wasSet = false;
    QByteArray m_previous;
};

bool writeFile(const QString &path, const QByteArray &contents)
{
    QFile file(path);
    return file.open(QIODevice::WriteOnly | QIODevice::Truncate)
           && file.write(contents) == contents.size();
}

QByteArray singleJointModelXml(const QByteArray &modelName)
{
    return QByteArray("<mujoco model=\"") + modelName
           + QByteArray("\"><compiler angle=\"radian\"/>"
                        "<option gravity=\"0 0 0\"/><worldbody>"
                        "<geom name=\"floor\" type=\"plane\" size=\"1 1 0.1\"/>"
                        "<body pos=\"0 0 0.3\"><joint name=\"j1\" type=\"hinge\" "
                        "range=\"-2 2\"/><geom type=\"box\" size=\"0.08 0.08 0.2\" "
                        "mass=\"1\"/><site name=\"tool_tcp_site\" pos=\"0 0 0.2\"/>"
                        "</body></worldbody><actuator><position joint=\"j1\" kp=\"20\"/>"
                        "</actuator></mujoco>");
}

bool createControllerFixture(const QDir &directory)
{
    const QByteArray manifest =
        "{\"data_source\":\"file\",\"default_model_key\":\"first\",\"models\":["
        "{\"key\":\"first\",\"name\":\"First\",\"xml_file\":\"first.xml\","
        "\"joints\":1,\"position_actuators\":true},"
        "{\"key\":\"second\",\"name\":\"Second\",\"xml_file\":\"second.xml\","
        "\"joints\":1,\"position_actuators\":true},"
        "{\"key\":\"missing\",\"name\":\"Missing\",\"xml_file\":\"missing.xml\","
        "\"joints\":1,\"position_actuators\":true}]}";
    return writeFile(directory.filePath(QStringLiteral("first.xml")),
                     singleJointModelXml("first"))
           && writeFile(directory.filePath(QStringLiteral("second.xml")),
                        singleJointModelXml("second"))
           && writeFile(directory.filePath(QStringLiteral("models.json")), manifest);
}

bool framebufferHasVariation(const QImage &image)
{
    if (image.isNull() || image.width() < 2 || image.height() < 2) return false;
    const QRgb first = image.pixel(0, 0);
    const int xStep = qMax(1, image.width() / 32);
    const int yStep = qMax(1, image.height() / 32);
    for (int y = 0; y < image.height(); y += yStep) {
        for (int x = 0; x < image.width(); x += xStep) {
            if (image.pixel(x, y) != first) return true;
        }
    }
    return false;
}

QString configuredMujocoLibrary()
{
    return qEnvironmentVariable("NEWVISI_MUJOCO_LIBRARY").trimmed();
}

} // namespace

class SimulationViewportTests : public QObject
{
    Q_OBJECT

private slots:
    void applicationSurfaceFormatSupportsVtkAndMujoco()
    {
        const QSurfaceFormat format = OpenGlSurfaceFormat::applicationDefault();
        QCOMPARE(format.renderableType(), QSurfaceFormat::OpenGL);
        QCOMPARE(format.majorVersion(), 3);
        QCOMPARE(format.minorVersion(), 2);
        QCOMPARE(format.profile(), QSurfaceFormat::CompatibilityProfile);
        QVERIFY(format.testOption(QSurfaceFormat::DeprecatedFunctions));
        QVERIFY(format.depthBufferSize() >= 24);
        QVERIFY(format.stencilBufferSize() >= 8);
        QCOMPARE(format.samples(), SimulationViewport::DefaultMsaaSampleCount);

        const QSurfaceFormat installed = QSurfaceFormat::defaultFormat();
        QCOMPARE(installed.profile(), QSurfaceFormat::CompatibilityProfile);
        QVERIFY(installed.testOption(QSurfaceFormat::DeprecatedFunctions));
    }

    void msaaConfigurationIsStartupOnlyAndSanitized()
    {
        ScopedEnvironmentVariable msaaEnvironment(
            "NEWVISI_SIMULATION_MSAA_SAMPLES");

        qunsetenv("NEWVISI_SIMULATION_MSAA_SAMPLES");
        {
            SimulationViewport viewport;
            QCOMPARE(viewport.requestedMsaaSampleCount(),
                     SimulationViewport::DefaultMsaaSampleCount);
            QCOMPARE(viewport.format().samples(),
                     SimulationViewport::DefaultMsaaSampleCount);
            QCOMPARE(viewport.actualMsaaSampleCount(), -1);
        }

        const QList<QPair<QByteArray, int>> supported = {
            {QByteArrayLiteral("0"), 0},
            {QByteArrayLiteral("2"), 2},
            {QByteArrayLiteral("4"), 4},
            {QByteArrayLiteral("8"), 8},
        };
        for (const auto &entry : supported) {
            msaaEnvironment.set(entry.first);
            SimulationViewport viewport;
            QCOMPARE(viewport.requestedMsaaSampleCount(), entry.second);
            QCOMPARE(viewport.format().samples(), entry.second);
        }

        msaaEnvironment.set("3");
        SimulationViewport invalidViewport;
        QCOMPARE(invalidViewport.requestedMsaaSampleCount(),
                 SimulationViewport::DefaultMsaaSampleCount);
        QCOMPARE(invalidViewport.format().samples(),
                 SimulationViewport::DefaultMsaaSampleCount);
    }

    void catalogAndListModelExposeManifestTruth()
    {
        const QString legacyRoot = qEnvironmentVariable("NEWVISI_LEGACY_ROOT").trimmed();
        const QDir legacyAssets(QDir(legacyRoot).filePath(QStringLiteral("assets")));
        const bool hasLegacyAssets = !legacyRoot.isEmpty() && legacyAssets.exists();
        const QDir assetRoot = hasLegacyAssets
                                   ? legacyAssets
                                   : QDir(QDir(QCoreApplication::applicationDirPath())
                                              .filePath(QStringLiteral("assets")));

        SimulationModelService service;
        SimulationModelCatalog catalog;
        const OperationResult result = service.loadCatalog(
            QStringLiteral(":/resources/demo/simulation_models.json"), assetRoot, catalog);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(catalog.models.size(), 8);
        QCOMPARE(catalog.defaultModelKey, QStringLiteral("jaka_A5_rvbust"));
        QCOMPARE(catalog.source.kind, DataSourceKind::Demo);
        QVERIFY(catalog.source.readOnly);
        QVERIFY(catalog.source.label.contains(QStringLiteral("演示")));

        SimulationModelListModel model;
        model.setModels(catalog.models);
        QCOMPARE(model.rowCount(), 8);
        QCOMPARE(model.roleNames().value(SimulationModelListModel::KeyRole),
                 QByteArrayLiteral("key"));
        QCOMPARE(model.roleNames().value(SimulationModelListModel::AvailableRole),
                 QByteArrayLiteral("available"));
        QCOMPARE(model.roleNames().value(SimulationModelListModel::DataSourceRole),
                 QByteArrayLiteral("dataSource"));

        const QModelIndex first = model.index(0, 0);
        QCOMPARE(model.data(first, SimulationModelListModel::KeyRole).toString(),
                 QStringLiteral("ur5e"));
        QCOMPARE(model.data(first, SimulationModelListModel::NameRole).toString(),
                 QStringLiteral("UR5e"));
        QCOMPARE(model.data(first, SimulationModelListModel::JointCountRole).toInt(), 6);
        QCOMPARE(model.data(first, SimulationModelListModel::DataSourceRole).toString(),
                 QStringLiteral("demo"));
        QCOMPARE(model.data(first, SimulationModelListModel::AvailableRole).toBool(),
                 QFileInfo(catalog.models.first().xmlPath).isFile());

        const int go2Row = model.indexOfKey(QStringLiteral("go2"));
        const int spotRow = model.indexOfKey(QStringLiteral("spot"));
        const int defaultRow = model.indexOfKey(catalog.defaultModelKey);
        QVERIFY(go2Row >= 0);
        QVERIFY(spotRow >= 0);
        QVERIFY(defaultRow >= 0);
        QCOMPARE(model.modelAt(go2Row)->qposOffset, 7);
        QCOMPARE(model.modelAt(go2Row)->qvelOffset, 6);
        QCOMPARE(model.modelAt(spotRow)->qposOffset, 7);
        QCOMPARE(model.modelAt(spotRow)->qvelOffset, 6);
        QCOMPARE(model.modelAt(defaultRow)->qposOffset, 0);
        QCOMPARE(model.modelAt(defaultRow)->qvelOffset, 0);
        QCOMPARE(model.modelAt(defaultRow)->source.kind, DataSourceKind::Demo);
        QVERIFY(model.modelAt(-1) == nullptr);
        QVERIFY(model.modelAt(model.rowCount()) == nullptr);

        if (hasLegacyAssets) {
            for (int row = 0; row < model.rowCount(); ++row) {
                QVERIFY2(model.data(model.index(row, 0),
                                    SimulationModelListModel::AvailableRole).toBool(),
                         qPrintable(model.modelAt(row)->xmlPath));
            }
        }
    }

    void asynchronousOfflineLoadingCancelsAndPreservesLastGoodModel()
    {
        QTemporaryDir temporary;
        QVERIFY(temporary.isValid());
        const QDir root(temporary.path());
        QVERIFY(createControllerFixture(root));
        if (QFileInfo(QDir(QCoreApplication::applicationDirPath())
                          .filePath(QStringLiteral("mujoco.dll"))).isFile()) {
            QSKIP("A deployed mujoco.dll prevents the forced-offline branch");
        }

        ScopedEnvironmentVariable libraryEnvironment("NEWVISI_MUJOCO_LIBRARY");
        ScopedEnvironmentVariable pathEnvironment("PATH");
        libraryEnvironment.set(QFile::encodeName(root.filePath(QStringLiteral("missing-mujoco.dll"))));
        pathEnvironment.set(QFile::encodeName(root.absolutePath()));

        SimulationViewport viewport;
        SimulationController controller(viewport,
                                        root.filePath(QStringLiteral("models.json")),
                                        root);
        QSignalSpy currentChanged(&controller, &SimulationController::currentModelChanged);
        QSignalSpy failed(&controller, &SimulationController::modelLoadFailed);

        QVERIFY(controller.requestModelLoad(QStringLiteral("first")));
        QTRY_VERIFY_WITH_TIMEOUT(!controller.isLoading(), 10000);
        QVERIFY2(controller.state() == SimulationController::State::OfflineReady,
                 qPrintable(controller.lastError()));
        QCOMPARE(controller.currentModelKey(), QStringLiteral("first"));
        QCOMPARE(viewport.currentModelKey(), QStringLiteral("first"));
        QVERIFY(!viewport.hasScene());
        QVERIFY(viewport.message().contains(QStringLiteral("离线预览")));

        currentChanged.clear();
        QVERIFY(controller.requestModelLoad(QStringLiteral("first")));
        QVERIFY(controller.requestModelLoad(QStringLiteral("second")));
        QTRY_VERIFY_WITH_TIMEOUT(!controller.isLoading(), 10000);
        QCOMPARE(controller.state(), SimulationController::State::OfflineReady);
        QCOMPARE(controller.currentModelKey(), QStringLiteral("second"));
        bool staleModelPublished = false;
        for (const QList<QVariant> &emission : currentChanged) {
            staleModelPublished |= emission.at(0).toString() == QStringLiteral("first");
        }
        QVERIFY(!staleModelPublished);

        QVERIFY(controller.requestModelLoad(QStringLiteral("first")));
        QVERIFY(controller.isLoading());
        controller.cancelModelLoad();
        QVERIFY(!controller.isLoading());
        QCOMPARE(controller.currentModelKey(), QStringLiteral("second"));
        QCOMPARE(controller.state(), SimulationController::State::OfflineReady);
        QTest::qWait(20);
        QCOMPARE(controller.currentModelKey(), QStringLiteral("second"));

        failed.clear();
        QVERIFY(controller.requestModelLoad(QStringLiteral("missing")));
        QTRY_VERIFY_WITH_TIMEOUT(!controller.isLoading() && !failed.isEmpty(), 10000);
        QCOMPARE(controller.currentModelKey(), QStringLiteral("second"));
        QCOMPARE(controller.state(), SimulationController::State::OfflineReady);
        QVERIFY(!controller.lastError().isEmpty());
        QCOMPARE(viewport.currentModelKey(), QStringLiteral("second"));
        controller.shutdown();
    }

    void configuredLegacyModelsInspectLoadResetAndPreserveHomePose()
    {
        const QString legacyRoot = qEnvironmentVariable("NEWVISI_LEGACY_ROOT").trimmed();
        const QString libraryPath = configuredMujocoLibrary();
        if (legacyRoot.isEmpty() || libraryPath.isEmpty()
            || !QFileInfo(libraryPath).isFile()) {
            QSKIP("Real legacy assets and NEWVISI_MUJOCO_LIBRARY are required");
        }
        const QDir assetRoot(QDir(legacyRoot).filePath(QStringLiteral("assets")));
        if (!assetRoot.exists()) QSKIP("The configured legacy asset directory is missing");

        SimulationModelService service;
        SimulationModelCatalog catalog;
        OperationResult result = service.loadCatalog(
            QStringLiteral(":/resources/demo/simulation_models.json"),
            assetRoot, catalog);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(catalog.models.size(), 8);

        for (const SimulationModelDescriptor &descriptor : catalog.models) {
            SimulationModelInspection inspection;
            result = service.inspectModel(descriptor, inspection);
            QVERIFY2(result.ok,
                     qPrintable(QStringLiteral("%1: %2")
                                    .arg(descriptor.key, result.message)));
            QCOMPARE(inspection.joints.size(), descriptor.jointCount);

            MujocoRuntime runtime;
            result = runtime.openModel(descriptor.xmlPath, libraryPath);
            QVERIFY2(result.ok,
                     qPrintable(QStringLiteral("%1: %2")
                                    .arg(descriptor.key, result.message)));
            QVector<double> home;
            QVERIFY(runtime.jointPositions(descriptor.qposOffset,
                                           descriptor.jointCount, home));
            QCOMPARE(home.size(), descriptor.jointCount);
            for (double value : home) QVERIFY(std::isfinite(value));

            QVector<double> velocities;
            QVERIFY(runtime.jointVelocities(descriptor.qvelOffset,
                                            descriptor.jointCount, velocities));
            for (double value : velocities) QVERIFY(std::abs(value) < 1.0e-12);
            if (descriptor.positionActuators) {
                QVERIFY2(runtime.setControlValues(0, home),
                         qPrintable(descriptor.key));
            }

            QVector<double> changed = home;
            if (!changed.isEmpty()) {
                changed[0] += 0.01;
                QVERIFY(runtime.setJointPositions(descriptor.qposOffset, changed));
                QVERIFY(runtime.zeroJointVelocities(descriptor.qvelOffset,
                                                    descriptor.jointCount));
            }
            QVERIFY(runtime.reset());
            QVector<double> resetPose;
            QVERIFY(runtime.jointPositions(descriptor.qposOffset,
                                           descriptor.jointCount, resetPose));
            QCOMPARE(resetPose.size(), home.size());
            for (int index = 0; index < home.size(); ++index) {
                QVERIFY2(std::abs(resetPose[index] - home[index]) < 1.0e-10,
                         qPrintable(descriptor.key));
            }
        }
    }

    void completedModelSwitchesReleaseSupersededMujocoLibraries()
    {
#ifndef Q_OS_WIN
        QSKIP("The loaded-library file lock assertion is Windows-specific");
#else
        const QString sourceLibrary = configuredMujocoLibrary();
        if (sourceLibrary.isEmpty() || !QFileInfo(sourceLibrary).isFile()) {
            QSKIP("NEWVISI_MUJOCO_LIBRARY is required");
        }

        QTemporaryDir temporary;
        QVERIFY(temporary.isValid());
        const QDir root(temporary.path());
        QVERIFY(createControllerFixture(root));
        const QString copiedLibrary = root.filePath(QStringLiteral("mujoco-lifetime.dll"));
        QVERIFY2(QFile::copy(sourceLibrary, copiedLibrary),
                 qPrintable(QStringLiteral("无法复制 MuJoCo 测试库：%1")
                                .arg(sourceLibrary)));

        ScopedEnvironmentVariable libraryEnvironment("NEWVISI_MUJOCO_LIBRARY");
        libraryEnvironment.set(QFile::encodeName(copiedLibrary));

        SimulationViewport viewport;
        SimulationController controller(viewport,
                                        root.filePath(QStringLiteral("models.json")),
                                        root);
        QVERIFY(controller.requestModelLoad(QStringLiteral("first")));
        QTRY_VERIFY_WITH_TIMEOUT(!controller.isLoading(), 10000);
        QCOMPARE(controller.state(), SimulationController::State::Paused);
        QCOMPARE(controller.currentModelKey(), QStringLiteral("first"));

        QVERIFY(controller.requestModelLoad(QStringLiteral("second")));
        QTRY_VERIFY_WITH_TIMEOUT(!controller.isLoading(), 10000);
        QCOMPARE(controller.state(), SimulationController::State::Paused);
        QCOMPARE(controller.currentModelKey(), QStringLiteral("second"));

        controller.shutdown();
        viewport.clearScene();
        const QString renamedLibrary = root.filePath(QStringLiteral("mujoco-released.dll"));
        QVERIFY2(QFile::rename(copiedLibrary, renamedLibrary),
                 "完成/换模任务仍持有旧 MujocoRuntime 或 DLL");
#endif
    }

    void taskPageKeepsOnePersistentViewportAcrossLifecycleChanges()
    {
        QTemporaryDir temporary;
        QVERIFY(temporary.isValid());
        const QDir root(temporary.path());
        QVERIFY(createControllerFixture(root));
        if (QFileInfo(QDir(QCoreApplication::applicationDirPath())
                          .filePath(QStringLiteral("mujoco.dll"))).isFile()) {
            QSKIP("A deployed mujoco.dll prevents deterministic offline page loading");
        }

        ScopedEnvironmentVariable libraryEnvironment("NEWVISI_MUJOCO_LIBRARY");
        ScopedEnvironmentVariable pathEnvironment("PATH");
        libraryEnvironment.set(QFile::encodeName(root.filePath(QStringLiteral("missing-mujoco.dll"))));
        pathEnvironment.set(QFile::encodeName(root.absolutePath()));

        TaskExecutionPage page(QStringLiteral(":/resources/demo/weld_tasks.json"),
                               root.filePath(QStringLiteral("models.json")), root,
                               nullptr);
        auto *host = page.findChild<QFrame *>(QStringLiteral("simulationViewportHost"));
        QVERIFY(host);
        QVERIFY(host->layout());
        QCOMPARE(int(page.findChildren<SimulationViewport *>().size()), 1);
        SimulationViewport *viewport = &page.simulationViewport();
        QWidget *originalParent = viewport->parentWidget();
        QCOMPARE(originalParent, host);
        QCOMPARE(host->layout()->count(), 1);
        QCOMPARE(host->layout()->itemAt(0)->widget(), viewport);
        QCOMPARE(page.simulationController().viewport(), viewport);

        QVERIFY(page.onPageActivated());
        QTRY_VERIFY_WITH_TIMEOUT(!page.simulationController().isLoading()
                                     && page.simulationController().state()
                                            == SimulationController::State::OfflineReady,
                                 10000);
        QVERIFY(viewport->isRenderingEnabled());
        for (int cycle = 0; cycle < 25; ++cycle) {
            page.onPageDeactivated();
            QVERIFY(!viewport->isRenderingEnabled());
            QCOMPARE(&page.simulationViewport(), viewport);
            QCOMPARE(viewport->parentWidget(), originalParent);
            QCOMPARE(int(page.findChildren<SimulationViewport *>().size()), 1);

            QVERIFY(page.onPageActivated());
            QVERIFY(viewport->isRenderingEnabled());
            QCOMPARE(&page.simulationViewport(), viewport);
            QCOMPARE(viewport->parentWidget(), originalParent);
            QCOMPARE(host->layout()->itemAt(0)->widget(), viewport);
        }
        page.onPageDeactivated();
        QVERIFY(!viewport->isRenderingEnabled());
    }

    void realRuntimeSupportsResetJointsResumeAndGenericTrajectory()
    {
        const QString libraryPath = configuredMujocoLibrary();
        if (libraryPath.isEmpty() || !QFileInfo(libraryPath).isFile()) {
            QSKIP("NEWVISI_MUJOCO_LIBRARY does not name a real MuJoCo library");
        }
        QTemporaryDir temporary;
        QVERIFY(temporary.isValid());
        const QDir root(temporary.path());
        QVERIFY(createControllerFixture(root));

        SimulationViewport viewport;
        SimulationController controller(viewport,
                                        root.filePath(QStringLiteral("models.json")),
                                        root);
        QSignalSpy logMessages(&controller, &SimulationController::logMessage);
        QVERIFY(controller.activate());
        QTRY_VERIFY_WITH_TIMEOUT(controller.state() != SimulationController::State::Unloaded
                                     && controller.state() != SimulationController::State::Loading,
                                 10000);
        QVERIFY2(controller.state() == SimulationController::State::Paused,
                 qPrintable(controller.lastError()));
        QCOMPARE(controller.currentModelKey(), QStringLiteral("first"));
        QVERIFY(viewport.hasScene());
        QVERIFY(viewport.scene());
        const std::shared_ptr<MujocoRuntime> runtime = viewport.scene()->runtime();
        QVERIFY(runtime);
        QVERIFY(runtime->hasModel());
        QVERIFY(!runtime->versionString().isEmpty());

        QVERIFY(controller.applyJointTargetsDegrees({30.0}));
        QCOMPARE(controller.state(), SimulationController::State::Paused);
        QVector<double> positions;
        QVERIFY(runtime->jointPositions(0, 1, positions));
        QCOMPARE(positions.size(), 1);
        QVERIFY(std::abs(positions.first() - 0.523598775598) < 1.0e-6);

        QVERIFY(controller.resetSimulation());
        QCOMPARE(controller.state(), SimulationController::State::Paused);
        QVERIFY(runtime->jointPositions(0, 1, positions));
        QVERIFY(std::abs(positions.first()) < 1.0e-9);
        QVERIFY(controller.pauseSimulation());
        QVERIFY(controller.resumeSimulation());
        QCOMPARE(controller.state(), SimulationController::State::Running);
        QTest::qWait(50);
        QVERIFY(controller.pauseSimulation());
        QCOMPARE(controller.state(), SimulationController::State::Paused);

        QVERIFY(controller.setGenericTrajectory({{0.0}, {0.2}}));
        QCOMPARE(controller.trajectoryWaypointCount(), 2);
        QVERIFY(controller.startGenericTrajectoryPreview());
        QVERIFY(controller.isTrajectoryPreviewActive());
        QTRY_COMPARE_WITH_TIMEOUT(controller.state(),
                                  SimulationController::State::Paused, 2500);
        QVERIFY(!controller.isTrajectoryPreviewActive());
        QVERIFY(runtime->jointPositions(0, 1, positions));
        QVERIFY(std::abs(positions.first() - 0.2) < 1.0e-3);

        bool sawGenericTrajectory = false;
        bool mislabeledAsPlanning = false;
        for (const QList<QVariant> &emission : logMessages) {
            const QString message = emission.at(0).toString();
            sawGenericTrajectory |= message.contains(QStringLiteral("通用轨迹"));
            mislabeledAsPlanning |= message.contains(QStringLiteral("焊缝路径规划"));
        }
        QVERIFY(sawGenericTrajectory);
        QVERIFY(!mislabeledAsPlanning);
        controller.clearGenericTrajectory();
        QCOMPARE(controller.trajectoryWaypointCount(), 0);
        controller.shutdown();
    }

    void realWindowsOpenGlSurvivesRepeatedPageLifecycle()
    {
#ifndef Q_OS_WIN
        QSKIP("This integration check requires Windows");
#else
        const QString libraryPath = configuredMujocoLibrary();
        if (libraryPath.isEmpty() || !QFileInfo(libraryPath).isFile()) {
            QSKIP("NEWVISI_MUJOCO_LIBRARY does not name a real MuJoCo library");
        }
        if (QGuiApplication::platformName().compare(QStringLiteral("windows"),
                                                    Qt::CaseInsensitive) != 0) {
            QSKIP("This integration check requires the native Windows platform plugin");
        }

        ScopedEnvironmentVariable msaaEnvironment(
            "NEWVISI_SIMULATION_MSAA_SAMPLES");
        msaaEnvironment.set("0");
        {
            SimulationViewport disabledViewport;
            QSignalSpy disabledSignal(
                &disabledViewport, &SimulationViewport::multisamplingConfigured);
            disabledViewport.resize(320, 240);
            disabledViewport.show();
            QTRY_VERIFY_WITH_TIMEOUT(disabledViewport.isValid(), 10000);
            QTRY_VERIFY_WITH_TIMEOUT(
                disabledViewport.actualMsaaSampleCount() >= 0, 10000);
            QCOMPARE(disabledViewport.requestedMsaaSampleCount(), 0);
            QCOMPARE(disabledViewport.actualMsaaSampleCount(), 0);
            QVERIFY(!disabledSignal.isEmpty());
            disabledViewport.hide();
        }
        msaaEnvironment.set("4");

        QTemporaryDir temporary;
        QVERIFY(temporary.isValid());
        const QDir root(temporary.path());
        QVERIFY(createControllerFixture(root));
        TaskExecutionPage page(QStringLiteral(":/resources/demo/weld_tasks.json"),
                               root.filePath(QStringLiteral("models.json")), root,
                               nullptr);
        page.resize(960, 640);
        SimulationViewport *viewport = &page.simulationViewport();
        QWidget *originalParent = viewport->parentWidget();
        QSignalSpy renderingErrors(viewport, &SimulationViewport::renderingError);
        QSignalSpy contextCreated(viewport, &SimulationViewport::openGlContextCreated);
        QSignalSpy multisampling(viewport,
                                 &SimulationViewport::multisamplingConfigured);
        QSignalSpy logMessages(&page.simulationController(),
                               &SimulationController::logMessage);

        page.show();
        QVERIFY(page.onPageActivated());
        QTRY_VERIFY_WITH_TIMEOUT(page.simulationController().state()
                                     != SimulationController::State::Unloaded
                                     && page.simulationController().state()
                                            != SimulationController::State::Loading,
                                 15000);
        QVERIFY2(page.simulationController().state()
                     == SimulationController::State::Paused,
                 qPrintable(page.simulationController().lastError()));
        QTRY_VERIFY_WITH_TIMEOUT(viewport->isValid(), 10000);
        QTRY_VERIFY_WITH_TIMEOUT(viewport->renderedFrameCount() > 0
                                     || !renderingErrors.isEmpty(),
                                 10000);
        if (!renderingErrors.isEmpty()) {
            QFAIL(qPrintable(renderingErrors.first().first().toString()));
        }
        QCOMPARE(viewport->requestedMsaaSampleCount(), 4);
        QTRY_VERIFY_WITH_TIMEOUT(viewport->actualMsaaSampleCount() >= 0, 10000);
        QCOMPARE(viewport->actualMsaaSampleCount(), 4);
        QVERIFY(!multisampling.isEmpty());
        bool sawMsaaLog = false;
        for (const QList<QVariant> &emission : logMessages) {
            sawMsaaLog |= emission.at(0).toString().contains(
                QStringLiteral("MSAA：请求 4x，实际 4x"));
        }
        QVERIFY(sawMsaaLog);
        QVERIFY(!contextCreated.isEmpty());
        QVERIFY(viewport->context());
        QCOMPARE(viewport->context()->format().profile(),
                 QSurfaceFormat::CompatibilityProfile);
        QOpenGLContext *originalContext = viewport->context();
        const quint64 originalGeneration = viewport->contextGeneration();
        const quint64 firstFrame = viewport->renderedFrameCount();
        const int topLevelCount = QApplication::topLevelWidgets().size();

        QImage framebuffer = viewport->grabFramebuffer();
        QVERIFY(!framebuffer.isNull());
        QVERIFY(framebufferHasVariation(framebuffer));
        page.simulationController().setCameraOrientation(45.0, -15.0);
        QTRY_VERIFY(std::abs(viewport->cameraState().azimuthDegrees - 45.0) < 1.0e-6);
        QTRY_VERIFY(std::abs(viewport->cameraState().elevationDegrees + 15.0) < 1.0e-6);

        for (int cycle = 0; cycle < 50; ++cycle) {
            page.onPageDeactivated();
            page.hide();
            QCoreApplication::processEvents();
            QVERIFY(!viewport->isRenderingEnabled());

            QVERIFY(page.onPageActivated());
            page.show();
            QCoreApplication::processEvents();
            QVERIFY(viewport->isRenderingEnabled());
            QCOMPARE(&page.simulationViewport(), viewport);
            QCOMPARE(viewport->parentWidget(), originalParent);
            QCOMPARE(int(page.findChildren<SimulationViewport *>().size()), 1);
            QCOMPARE(viewport->context(), originalContext);
            QCOMPARE(viewport->contextGeneration(), originalGeneration);
            QCOMPARE(viewport->actualMsaaSampleCount(), 4);
            QCOMPARE(QApplication::topLevelWidgets().size(), topLevelCount);
        }

        viewport->update();
        QTRY_VERIFY_WITH_TIMEOUT(viewport->renderedFrameCount() > firstFrame, 10000);
        const QString lastRenderingError = renderingErrors.isEmpty()
                                               ? QString()
                                               : renderingErrors.last().first().toString();
        QVERIFY2(renderingErrors.isEmpty(), qPrintable(lastRenderingError));
        framebuffer = viewport->grabFramebuffer();
        QVERIFY(!framebuffer.isNull());
        QVERIFY(framebufferHasVariation(framebuffer));
        page.onPageDeactivated();
        page.hide();
#endif
    }
};

int runSimulationViewportTests(int argc, char **argv)
{
    SimulationViewportTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestSimulationViewport.moc"
