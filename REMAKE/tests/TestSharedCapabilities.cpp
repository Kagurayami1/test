#include "hardware/HardwareBackendFactory.h"
#include "hardware/HardwareCallGuard.h"
#include "hardware/HardwareParameterValidator.h"
#include "hardware/HardwareSession.h"
#include "rendering/SimulationModelService.h"
#include "rendering/SimulationSession.h"
#include "services/CaptureOverlayService.h"
#include "services/ExecutionStateMachine.h"
#include "services/GeometryService.h"
#include "services/RuntimeEventStore.h"
#include "services/StorageServices.h"
#include "services/TelemetryService.h"
#include "services/TransformService.h"
#include "services/WorkpieceDataService.h"

#include <QDirIterator>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSignalSpy>
#include <QTemporaryDir>
#include <QTest>
#include <QThread>

#include <atomic>
#include <memory>
#include <stdexcept>

using namespace newvisi;

namespace {

bool writeFile(const QString &path, const QByteArray &data)
{
    QFile file(path);
    if (!file.open(QIODevice::WriteOnly | QIODevice::Truncate)) return false;
    return file.write(data) == data.size();
}

class FakeRobotBackend final : public IRobotBackend
{
public:
    QString key() const override { return QStringLiteral("fake-robot"); }
    QString label() const override { return QStringLiteral("测试机器人"); }
    QVector<DeviceParameterSpec> parameterSpecs() const override { return {}; }
    OperationResult configure(const QVariantMap &) override { return OperationResult::success(); }
    OperationResult connectDevice(const CancellationToken & = {}) override
    {
        m_status.state = ConnectionState::Connected;
        m_status.operational = true;
        return OperationResult::success();
    }
    OperationResult disconnectDevice() override
    {
        m_status.state = ConnectionState::Disconnected;
        m_status.operational = false;
        return OperationResult::success();
    }
    HardwareStatus status() const override { return m_status; }
    OperationResult readTelemetry(TelemetrySnapshot &snapshot,
                                  const CancellationToken &token = {}) override
    {
        calledThread = QThread::currentThreadId();
        for (int index = 0; index < delaySteps; ++index) {
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("遥测已取消"));
            }
            QThread::msleep(2);
        }
        snapshot.timestamp = QDateTime::currentDateTimeUtc();
        snapshot.tcp = tcp;
        snapshot.jointsRadians = {0.0, 0.1};
        return telemetryResult;
    }
    OperationResult readIo(IoSnapshot &snapshot,
                           const CancellationToken &token = {}) override
    {
        calledThread = QThread::currentThreadId();
        if (token.isCancellationRequested()) {
            return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("IO 已取消"));
        }
        snapshot.timestamp = QDateTime::currentDateTimeUtc();
        snapshot.digitalInputs = {true, false};
        return OperationResult::success();
    }

    Pose6 tcp;
    int delaySteps = 0;
    Qt::HANDLE calledThread = nullptr;
    OperationResult telemetryResult = OperationResult::success();

private:
    HardwareStatus m_status;
};

class FakeCameraBackend final : public ICameraBackend
{
public:
    QString key() const override { return QStringLiteral("fake-camera"); }
    QString label() const override { return QStringLiteral("测试相机"); }
    QVector<DeviceParameterSpec> parameterSpecs() const override { return {}; }
    OperationResult configure(const QVariantMap &) override { return OperationResult::success(); }
    OperationResult connectDevice(const CancellationToken & = {}) override { return OperationResult::success(); }
    OperationResult disconnectDevice() override { return OperationResult::success(); }
    HardwareStatus status() const override { return {}; }
    OperationResult capturePointCloud(const QString &outputPath,
                                      const CancellationToken &token = {}) override
    {
        for (int index = 0; index < delaySteps; ++index) {
            if (token.isCancellationRequested()) {
                return OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("采集已取消"));
            }
            QThread::msleep(2);
        }
        if (!writeFile(outputPath,
                       "VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n"
                       "COUNT 1 1 1\nWIDTH 2\nHEIGHT 1\nPOINTS 2\nDATA ascii\n"
                       "1 2 3\n4 5 6\n")) {
            return OperationResult::failure(ErrorCode::IoError, QStringLiteral("写入测试点云失败"));
        }
        return OperationResult::success();
    }

    int delaySteps = 0;
};

} // namespace

class SharedCapabilityTests : public QObject
{
    Q_OBJECT

private slots:
    void workpieceFormatsValidateFieldsAndResolveSidecars()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString stlPath = QDir(directory.path()).filePath(QStringLiteral("part.stl"));
        QVERIFY(writeFile(stlPath, "solid s\nendsolid s\n"));
        const QString weldPath = QDir(directory.path()).filePath(QStringLiteral("part.welds.json"));
        QVERIFY(writeFile(weldPath,
                          R"({"unit":"mm","welds":[{"weld_id":"w1","polyline_points_cad":[[0,0,0],[1,2,3]],"status":"ready"}]})"));

        WorkpieceDataService service;
        QVector<WeldSeam> seams;
        OperationResult result = service.loadWeldSidecar(weldPath, seams);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(seams.size(), 1);
        QCOMPARE(seams.first().points.size(), 2);
        QCOMPARE(service.weldSidecarPath(QDir(directory.path()).filePath(QStringLiteral("part.sampled.pcd"))), weldPath);

        const QString invalidPath = QDir(directory.path()).filePath(QStringLiteral("invalid.welds.json"));
        QVERIFY(writeFile(invalidPath, R"({"welds":[{"polyline_points_cad":[]}]})"));
        result = service.loadWeldSidecar(invalidPath, seams);
        QVERIFY(!result);
        QCOMPARE(result.code, ErrorCode::InvalidFormat);
        QCOMPARE(result.details.value(QStringLiteral("field")).toString(), QStringLiteral("weld_id"));

        const QString posePath = QDir(directory.path()).filePath(QStringLiteral("part.pose.json"));
        QVERIFY(writeFile(posePath,
                          R"({"schema_version":1,"workpiece_id":"p1","workpiece_name":"part","stl_path":"part.stl","frame":"robot_base","transform_4x4":[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]],"pos_mm":[0,0,0],"quat_wxyz":[1,0,0,0],"registration":{"coarse_method":"fpfh","fine_method":"icp","fitness":1.0,"rmse_mm":0.1,"source_point_count":10,"sampled_stl_point_count":11,"duration_ms":12}})"));
        WorkpiecePoseResult pose;
        result = service.loadPoseResult(posePath, pose);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(pose.workpieceId, QStringLiteral("p1"));
        QCOMPARE(pose.stlPath, QFileInfo(stlPath).absoluteFilePath());
    }

    void geometryLoadsPcdAndStlAndTransformsUnits()
    {
        QTemporaryDir directory;
        const QString pcdPath = QDir(directory.path()).filePath(QStringLiteral("points.pcd"));
        QVERIFY(writeFile(pcdPath,
                          "VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n"
                          "COUNT 1 1 1\nWIDTH 2\nHEIGHT 1\nPOINTS 2\nDATA ascii\n"
                          "1000 0 0\n0 2000 0\n"));
        const QString stlPath = QDir(directory.path()).filePath(QStringLiteral("mesh.stl"));
        QVERIFY(writeFile(stlPath,
                          "solid test\nfacet normal 0 0 1\nouter loop\n"
                          "vertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\n"
                          "endloop\nendfacet\nendsolid test\n"));

        GeometryService geometry;
        PointCloudData cloud;
        OperationResult result = geometry.loadPcd(pcdPath, cloud);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(cloud.points.size(), 2);
        MeshData mesh;
        result = geometry.loadStl(stlPath, mesh);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(mesh.triangles.size(), 1);
        QCOMPARE(geometry.polylineLength({QVector3D(0, 0, 0), QVector3D(3, 4, 0)}), 5.0);
        QVERIFY(!geometry.createThumbnail(mesh, QSize(120, 80)).isNull());

        TransformService transform;
        QMatrix4x4 identity;
        identity.setToIdentity();
        PointCloudOverlayConfig config;
        PointCloudData transformed;
        result = transform.transformCaptureToSimulation(cloud, {}, identity, config, transformed);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(transformed.unit, QStringLiteral("m"));
        QVERIFY(qAbs(transformed.points.first().x() - 1.0F) < 1.0e-6F);
        QVERIFY(qAbs(transformed.points.last().y() - 2.0F) < 1.0e-6F);
    }

    void simulationManifestInspectionAndOfflineLifecycle()
    {
        QTemporaryDir directory;
        const QString xmlPath = QDir(directory.path()).filePath(QStringLiteral("model.xml"));
        QVERIFY(writeFile(xmlPath,
                          R"(<mujoco><compiler angle="radian"/><worldbody><geom name="floor" type="plane" size="1 1 0.1"/><body pos="0 0 0.5"><joint name="j1" range="-1 2"/><geom type="box" size="0.1 0.1 0.1" mass="1"/><site name="tool_tcp_site" pos="0 0 -0.2"/></body></worldbody></mujoco>)"));
        const QString manifestPath = QDir(directory.path()).filePath(QStringLiteral("models.json"));
        QVERIFY(writeFile(manifestPath,
                          R"({"models":[{"key":"test","name":"Test","xml_file":"model.xml","joints":1,"tool_tcp_m":[0,0,-0.2]}]})"));
        SimulationModelService service;
        QVector<SimulationModelDescriptor> models;
        OperationResult result = service.loadManifest(manifestPath, QDir(directory.path()), models);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(models.size(), 1);
        SimulationModelInspection inspection;
        result = service.inspectModel(models.first(), inspection);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(inspection.joints.size(), 1);
        QCOMPARE(inspection.joints.first().minimumRadians, -1.0);
        QVERIFY(inspection.hasFloorPlane);
        QVERIFY(inspection.xmlToolSiteMeters.has_value());

        SimulationSession session(service);
        QVERIFY(session.load(models.first()));
        QCOMPARE(session.state(), SimulationSessionState::OfflineReady);
        result = session.start();
        if (qEnvironmentVariableIsEmpty("NEWVISI_MUJOCO_LIBRARY")) {
            QVERIFY(!result);
            QCOMPARE(result.code, ErrorCode::NotIntegrated);
        } else {
            QVERIFY2(result.ok, qPrintable(result.message));
            QCOMPARE(session.state(), SimulationSessionState::Running);
            QVERIFY(session.step(3));
            QVERIFY(session.stop());
            QCOMPARE(session.state(), SimulationSessionState::Stopped);
        }
        result = HardwareCallGuard::invoke(QStringLiteral("throwing-backend"), []() -> OperationResult {
            throw std::runtime_error("vendor failure");
        });
        QCOMPARE(result.code, ErrorCode::BackendError);
        QCOMPARE(result.details.value(QStringLiteral("operation")).toString(), QStringLiteral("throwing-backend"));
        session.setPointOverlay({{QVector3D(1, 2, 3)}, {}, QStringLiteral("mm")});
        QCOMPARE(session.pointOverlay().points.size(), 1);
        session.clearOverlays();
        QVERIFY(session.pointOverlay().points.isEmpty());
    }

    void legacySamplesAndJakaContractWhenAvailable()
    {
        const QString legacyRoot = qEnvironmentVariable("NEWVISI_LEGACY_ROOT");
        if (legacyRoot.isEmpty() || !QDir(legacyRoot).exists()) QSKIP("NEWVISI_LEGACY_ROOT not set");

        SimulationModelService simulation;
        QVector<SimulationModelDescriptor> models;
        OperationResult result = simulation.loadManifest(QStringLiteral(":/resources/demo/simulation_models.json"),
                                                         QDir(QDir(legacyRoot).filePath(QStringLiteral("assets"))), models);
        QVERIFY2(result.ok, qPrintable(result.message));
        const auto iterator = std::find_if(models.cbegin(), models.cend(), [](const auto &model) {
            return model.key == QStringLiteral("jaka_A5_rvbust");
        });
        QVERIFY(iterator != models.cend());
        SimulationModelInspection inspection;
        result = simulation.inspectModel(*iterator, inspection);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(inspection.joints.size(), 6);
        QVERIFY(inspection.hasFloorPlane);
        const QVector<QPair<double, double>> expected{{-6.283185307, 6.283185307},
                                                      {-1.483529864, 4.625122517},
                                                      {-3.054326191, 3.054326191},
                                                      {-1.483529864, 4.625122517},
                                                      {-6.283185307, 6.283185307},
                                                      {-3.316125579, 0.174532925}};
        for (int index = 0; index < expected.size(); ++index) {
            QVERIFY(qAbs(inspection.joints[index].minimumRadians - expected[index].first) < 1.0e-7);
            QVERIFY(qAbs(inspection.joints[index].maximumRadians - expected[index].second) < 1.0e-7);
        }
        QVERIFY(iterator->toolTcpMeters.has_value());
        QVERIFY(qAbs(iterator->toolTcpMeters->z() + 0.188467F) < 1.0e-6F);

        WorkpieceDataService workpieces;
        const QDir stlRoot(QDir(legacyRoot).filePath(QStringLiteral("resources/stl")));
        const QVector<WorkpieceCatalogEntry> catalog = workpieces.scanCatalog(stlRoot);
        QVERIFY(!catalog.isEmpty());
        bool loadedWeld = false;
        for (const WorkpieceCatalogEntry &entry : catalog) {
            const QString sidecar = workpieces.weldSidecarPath(entry.filePath);
            if (!QFileInfo::exists(sidecar)) continue;
            QVector<WeldSeam> seams;
            result = workpieces.loadWeldSidecar(sidecar, seams);
            QVERIFY2(result.ok, qPrintable(result.message));
            QVERIFY(!seams.isEmpty());
            loadedWeld = true;
            break;
        }
        QVERIFY2(loadedWeld, "No current legacy weld sidecar matched a workpiece sample");
    }

    void hardwareFactoryValidatesAndStubNeverPretendsOnline()
    {
        DeviceParameterSpec port{QStringLiteral("port"), QStringLiteral("端口"), QMetaType::Int,
                                 1000, 1.0, 65535.0, {}, {}};
        QVariantMap normalized;
        OperationResult result = HardwareParameterValidator::validate({port}, {{QStringLiteral("port"), 70000}}, normalized);
        QVERIFY(!result);
        QCOMPARE(result.code, ErrorCode::InvalidArgument);
        QVERIFY(HardwareParameterValidator::validate({port}, {{QStringLiteral("port"), QStringLiteral("1001")}}, normalized));
        QCOMPARE(normalized.value(QStringLiteral("port")).toInt(), 1001);

        HardwareBackendFactory factory;
        std::unique_ptr<IRobotBackend> robot = factory.createRobot(QStringLiteral("stub"));
        std::unique_ptr<ICameraBackend> camera = factory.createCamera(QStringLiteral("stub"));
        QVERIFY(robot);
        QVERIFY(camera);
        QVERIFY(robot->configure({}));
        QVERIFY(robot->connectDevice());
        QCOMPARE(robot->status().state, ConnectionState::OfflineStub);
        QVERIFY(!robot->status().operational);
        QVERIFY(robot->status().source.isDemo());
        TelemetrySnapshot snapshot;
        result = robot->readTelemetry(snapshot);
        QCOMPARE(result.code, ErrorCode::NotIntegrated);

        HardwareSession session;
        session.setRobot(std::move(robot));
        session.setCamera(std::move(camera));
        QVERIFY(session.disconnectAll());
    }

    void capturePipelineTransformsAndCanBeCancelled()
    {
        QTemporaryDir directory;
        const QString handEye = QDir(directory.path()).filePath(QStringLiteral("handeye.txt"));
        const QString overlay = QDir(directory.path()).filePath(QStringLiteral("overlay.json"));
        const QString pcd = QDir(directory.path()).filePath(QStringLiteral("capture.pcd"));
        QVERIFY(writeFile(handEye, "HANDEYE\n1 0 0 0\n0 1 0 0\n0 0 1 0\n0 0 0 1\nEND_HANDEYE\n"));
        QVERIFY(writeFile(overlay, R"({"offset_m":[0.1,0,0],"use_pcd_color":false,"point_color_rgb":[1,2,3]})"));

        FakeRobotBackend robot;
        FakeCameraBackend camera;
        CaptureOverlayService service;
        CaptureOverlayOutput output;
        const CaptureOverlayRequest request{pcd, handEye, overlay, 100};
        OperationResult result = service.run(request, camera, robot, output);
        QVERIFY2(result.ok, qPrintable(result.message));
        QCOMPARE(output.simulationCloud.points.size(), 2);
        QVERIFY(qAbs(output.simulationCloud.points.first().x() - 0.101F) < 1.0e-6F);
        QCOMPARE(output.simulationCloud.colors.first(), QColor(1, 2, 3));

        TaskExecutor executor;
        camera.delaySteps = 100;
        auto asyncOutput = std::make_shared<CaptureOverlayOutput>();
        TaskHandle *handle = service.submit(executor, request, camera, robot, asyncOutput);
        QSignalSpy spy(handle, &TaskHandle::finished);
        QThread::msleep(10);
        handle->cancel();
        QVERIFY(spy.wait(3000));
        QCOMPARE(handle->result().code, ErrorCode::Cancelled);
        QVERIFY(executor.shutdown());
    }

    void executionTelemetryAndRuntimeEventsHaveExplicitOwnership()
    {
        ExecutionStateMachine machine;
        QSignalSpy stateSpy(&machine, &ExecutionStateMachine::stateChanged);
        QVERIFY(machine.apply(ExecutionEvent::Prepare));
        QVERIFY(machine.apply(ExecutionEvent::Start));
        QVERIFY(machine.apply(ExecutionEvent::Pause));
        QVERIFY(machine.apply(ExecutionEvent::Disconnect));
        QCOMPARE(machine.state(), ExecutionState::Disconnected);
        QVERIFY(machine.apply(ExecutionEvent::Reconnect));
        QVERIFY(!machine.apply(ExecutionEvent::Resume));
        QCOMPARE(stateSpy.count(), 5);

        FakeRobotBackend robot;
        TaskExecutor executor;
        TelemetryService telemetry;
        auto snapshot = std::make_shared<TelemetrySnapshot>();
        const Qt::HANDLE uiThread = QThread::currentThreadId();
        TaskHandle *handle = telemetry.requestRobotSnapshot(executor, robot, snapshot);
        QSignalSpy finished(handle, &TaskHandle::finished);
        QVERIFY(finished.wait(2000));
        QVERIFY(handle->result());
        QVERIFY(robot.calledThread != nullptr);
        QVERIFY(robot.calledThread != uiThread);
        QVERIFY(executor.shutdown());

        TaskExecutor timeoutExecutor;
        robot.delaySteps = 10;
        auto timedSnapshot = std::make_shared<TelemetrySnapshot>();
        TaskHandle *timed = telemetry.requestRobotSnapshot(timeoutExecutor, robot, timedSnapshot, 1);
        QSignalSpy timedFinished(timed, &TaskHandle::finished);
        QVERIFY(timedFinished.wait(2000));
        QCOMPARE(timed->result().code, ErrorCode::Timeout);
        QVERIFY(timeoutExecutor.shutdown());

        RuntimeEventStore events;
        events.appendAlarm({QDateTime::currentDateTimeUtc(), QStringLiteral("E1"), QStringLiteral("测试"), QStringLiteral("warning"), true});
        QCOMPARE(events.alarms().size(), 1);
        IoSnapshot io;
        io.digitalInputs = {true};
        events.updateIo(io);
        QCOMPARE(events.io().digitalInputs, QVector<bool>({true}));
    }

    void parameterAndReportStoresExposeSourceAndHidePersistence()
    {
        MemoryParameterStore demo(demoSource(QStringLiteral("demo-params"), QStringLiteral("演示参数")),
                                  {{QStringLiteral("speed"), 10}});
        QVERIFY(demo.source().isDemo());
        QVERIFY(demo.source().readOnly);
        QVariantMap values;
        QVERIFY(demo.load(values));
        QCOMPARE(values.value(QStringLiteral("speed")).toInt(), 10);
        QCOMPARE(demo.save({}).code, ErrorCode::InvalidArgument);

        QTemporaryDir directory;
        JsonParameterStore parameters(QDir(directory.path()).filePath(QStringLiteral("params.json")));
        QVERIFY(parameters.save({{QStringLiteral("mode"), QStringLiteral("offline")}}));
        values.clear();
        QVERIFY(parameters.load(values));
        QCOMPARE(values.value(QStringLiteral("mode")).toString(), QStringLiteral("offline"));
        QCOMPARE(parameters.source().kind, DataSourceKind::File);

        JsonReportStore reports(QDir(directory.path()).filePath(QStringLiteral("reports.json")));
        const QVector<ProductionReportRecord> input{{QDate(2026, 7, 1), QStringLiteral("A"), 5, 4, 1, 12.5},
                                                    {QDate(2026, 7, 2), QStringLiteral("B"), 3, 3, 0, 8.0}};
        QVERIFY(reports.replace(input));
        QVector<ProductionReportRecord> output;
        QVERIFY(reports.query(QDate(2026, 7, 2), QDate(2026, 7, 2), output));
        QCOMPARE(output.size(), 1);
        QCOMPARE(output.first().workpiece, QStringLiteral("B"));
    }
};

int runSharedCapabilityTests(int argc, char **argv)
{
    SharedCapabilityTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestSharedCapabilities.moc"
