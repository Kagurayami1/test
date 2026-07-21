#include "app/AppContext.h"
#include "models/AppStatusModel.h"
#include "pages/workpiece_preview/FrameRateSampler.h"
#include "pages/workpiece_preview/WorkpiecePreviewController.h"
#include "pages/workpiece_preview/WorkpiecePreviewPage.h"
#include "pages/workpiece_preview/WorkpiecePreviewSidebarPresenter.h"
#include "pages/workpiece_preview/WorkpieceViewportOverlay.h"
#include "pages/workpiece_preview/WorkpieceViewportPresenter.h"
#include "pages/workpiece_preview/rendering/WorkpieceGeometryScene.h"
#include "pages/workpiece_preview/rendering/WorkpieceInteractionController.h"
#include "pages/workpiece_preview/rendering/GeometryViewport.h"
#include "rendering/vtk/VtkRenderScheduler.h"
#include "rendering/vtk/VtkViewportBase.h"
#include "rendering/vtk/layers/VtkPointCloudLayer.h"
#include "services/AppLogService.h"
#include "services/GeometryService.h"
#include "services/TaskExecutor.h"
#include "services/WorkpieceDataService.h"
#include "shell/MainWindow.h"

#include <QAction>
#include <QComboBox>
#include <QDir>
#include <QElapsedTimer>
#include <QEvent>
#include <QFile>
#include <QFileInfo>
#include <QFrame>
#include <QGuiApplication>
#include <QImage>
#include <QOpenGLContext>
#include <QLabel>
#include <QMenu>
#include <QMouseEvent>
#include <QPainter>
#include <QPixmap>
#include <QPushButton>
#include <QSignalSpy>
#include <QSurfaceFormat>
#include <QTemporaryDir>
#include <QTest>
#include <QThread>

#include <vtkNew.h>
#include <vtkRenderer.h>

#include <cmath>
#include <memory>

using namespace newvisi;

namespace {

bool writeFile(const QString &path, const QByteArray &contents)
{
    QDir().mkpath(QFileInfo(path).absolutePath());
    QFile file(path);
    return file.open(QIODevice::WriteOnly | QIODevice::Truncate)
        && file.write(contents) == contents.size();
}

QByteArray validStl()
{
    return QByteArrayLiteral(
        "solid preview\n"
        "facet normal 0 0 1\nouter loop\n"
        "vertex 0 0 0\nvertex 20 0 0\nvertex 0 20 0\n"
        "endloop\nendfacet\nendsolid preview\n");
}

QByteArray validPcd()
{
    return QByteArrayLiteral(
        "VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n"
        "COUNT 1 1 1\nWIDTH 4\nHEIGHT 1\nPOINTS 4\nDATA ascii\n"
        "0 0 0\n20 0 0\n20 20 0\n0 20 5\n");
}

QByteArray validWelds()
{
    return QByteArrayLiteral(
        R"({"unit":"mm","welds":[)"
        R"({"weld_id":"W0001","status":"accepted","polyline_points_cad":[[0,0,0],[10,0,0]]},)"
        R"({"weld_id":"W0002","polyline_points_cad":[[0,0,0],[0,10,0]]}]})");
}

QByteArray offsetPcd()
{
    return QByteArrayLiteral(
        "VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n"
        "COUNT 1 1 1\nWIDTH 4\nHEIGHT 1\nPOINTS 4\nDATA ascii\n"
        "-10 -20 -5\n10 -20 -5\n10 0 -5\n-10 0 0\n");
}

MeshData closedCubeMesh()
{
    const QVector3D p000(-1.0F, -1.0F, -1.0F);
    const QVector3D p001(-1.0F, -1.0F, 1.0F);
    const QVector3D p010(-1.0F, 1.0F, -1.0F);
    const QVector3D p011(-1.0F, 1.0F, 1.0F);
    const QVector3D p100(1.0F, -1.0F, -1.0F);
    const QVector3D p101(1.0F, -1.0F, 1.0F);
    const QVector3D p110(1.0F, 1.0F, -1.0F);
    const QVector3D p111(1.0F, 1.0F, 1.0F);

    MeshData mesh;
    mesh.triangles = {
        {{}, p000, p010, p110}, {{}, p000, p110, p100},
        {{}, p001, p101, p111}, {{}, p001, p111, p011},
        {{}, p000, p100, p101}, {{}, p000, p101, p001},
        {{}, p010, p011, p111}, {{}, p010, p111, p110},
        {{}, p000, p001, p011}, {{}, p000, p011, p010},
        {{}, p100, p110, p111}, {{}, p100, p111, p101}
    };
    mesh.boundsMin = p000;
    mesh.boundsMax = p111;
    return mesh;
}

MeshData curvedCylinderMesh()
{
    constexpr int segments = 96;
    constexpr int levels = 16;
    constexpr double pi = 3.14159265358979323846;
    const auto point = [=](int segment, int level) {
        const double angle = 2.0 * pi * double(segment % segments)
                             / double(segments);
        const float z = -1.0F + 2.0F * float(level) / float(levels);
        const float radius = 1.0F + 0.08F * std::cos(float(pi) * z);
        return QVector3D(radius * float(std::cos(angle)),
                         radius * float(std::sin(angle)), z);
    };

    MeshData mesh;
    mesh.triangles.reserve(segments * levels * 2);
    for (int level = 0; level < levels; ++level) {
        for (int segment = 0; segment < segments; ++segment) {
            const QVector3D a = point(segment, level);
            const QVector3D b = point(segment + 1, level);
            const QVector3D c = point(segment, level + 1);
            const QVector3D d = point(segment + 1, level + 1);
            mesh.triangles.push_back({{}, a, b, c});
            mesh.triangles.push_back({{}, b, d, c});
        }
    }
    mesh.boundsMin = QVector3D(-1.08F, -1.08F, -1.0F);
    mesh.boundsMax = QVector3D(1.08F, 1.08F, 1.0F);
    return mesh;
}

} // namespace

class WorkpiecePreviewTests : public QObject
{
    Q_OBJECT

private slots:
    void sharedRenderSchedulerCoalescesCrossThreadRequestsAndStopsCleanly()
    {
        VtkRenderScheduler scheduler;
        QSignalSpy renderDue(&scheduler, &VtkRenderScheduler::renderDue);

        scheduler.requestRender();
        scheduler.requestRender();
        scheduler.requestRender();
        QVERIFY(scheduler.isPending());
        QTRY_COMPARE(renderDue.count(), 1);
        QVERIFY(!scheduler.isPending());

        std::unique_ptr<QThread> worker(QThread::create([&scheduler] {
            scheduler.requestRender();
            scheduler.requestRender();
            scheduler.requestRender();
        }));
        worker->start();
        QTRY_COMPARE(renderDue.count(), 2);
        QVERIFY(worker->wait(3000));

        scheduler.requestRender();
        QVERIFY(scheduler.isPending());
        scheduler.stop();
        QVERIFY(scheduler.isStopped());
        QVERIFY(!scheduler.isPending());
        QCoreApplication::processEvents();
        QCOMPARE(renderDue.count(), 2);
        scheduler.requestRender();
        QCoreApplication::processEvents();
        QCOMPARE(renderDue.count(), 2);

        auto *queuedThenDestroyed = new VtkRenderScheduler;
        queuedThenDestroyed->requestRender();
        delete queuedThenDestroyed;
        QCoreApplication::processEvents();
    }

    void sharedViewportOwnsOneRuntimeAndShutdownIsIdempotentBeforeShow()
    {
        VtkViewportBase viewport;
        QVERIFY(viewport.usesVtkRenderWindow());
        QVERIFY(viewport.renderSurfaceIdentity() != 0);
        const quintptr renderWindow = viewport.renderWindowIdentity();
        QVERIFY(renderWindow != 0);
        QCOMPARE(viewport.format().profile(), QSurfaceFormat::CoreProfile);
        QVERIFY(viewport.format().depthBufferSize() >= 24);

        QSignalSpy frames(&viewport, &VtkViewportBase::frameRendered);
        viewport.requestRender();
        std::unique_ptr<QThread> shutdownWorker(QThread::create([&viewport] {
            viewport.shutdown();
        }));
        shutdownWorker->start();
        QTRY_VERIFY(viewport.isShutdown());
        QVERIFY(shutdownWorker->wait(3000));
        viewport.shutdown();
        QCoreApplication::processEvents();

        QVERIFY(viewport.isShutdown());
        QVERIFY(!viewport.isRenderingEnabled());
        QVERIFY(!viewport.usesVtkRenderWindow());
        QCOMPARE(viewport.renderWindowIdentity(), renderWindow);
        QCOMPARE(frames.count(), 0);
    }

    void screenPanStepTracksVisibleScale()
    {
        QCOMPARE(GeometryViewport::worldUnitsPerScreenStep(100.0, 500), 6.4);
        QCOMPARE(GeometryViewport::worldUnitsPerScreenStep(50.0, 500), 3.2);
        QCOMPARE(GeometryViewport::worldUnitsPerScreenStep(100.0, 1000), 3.2);
        QCOMPARE(GeometryViewport::worldUnitsPerScreenStep(0.0, 500), 0.0);
        QCOMPARE(GeometryViewport::worldUnitsPerScreenStep(100.0, 0), 0.0);
    }

    void runtimeOverlayPublishesSixDirectionsAndRealFrameSamples()
    {
        QWidget host;
        host.resize(800, 600);
        WorkpieceViewportOverlay overlay(&host);
        FrameRateSampler sampler;
        connect(&sampler, &FrameRateSampler::framesPerSecondChanged,
                &overlay, &WorkpieceViewportOverlay::setFramesPerSecond);
        overlay.syncGeometry(host.rect());
        overlay.setSceneAvailable(true);
        overlay.setViewportActive(true);
        sampler.setActive(true);
        host.show();
        QTRY_VERIFY(overlay.isVisible());
        QCOMPARE(overlay.framesPerSecondText(), QStringLiteral("FPS: --"));

        QSignalSpy direction(&overlay,
                             &WorkpieceViewportOverlay::viewDirectionRequested);
        const QVector<GeometryViewDirection> directions = {
            GeometryViewDirection::PositiveX,
            GeometryViewDirection::NegativeX,
            GeometryViewDirection::PositiveY,
            GeometryViewDirection::NegativeY,
            GeometryViewDirection::PositiveZ,
            GeometryViewDirection::NegativeZ
        };
        for (GeometryViewDirection viewDirection : directions) {
            const QRect target = overlay.directionHitRect(viewDirection);
            QVERIFY(target.isValid());
            QTest::mouseClick(&overlay, Qt::LeftButton, Qt::NoModifier,
                              target.center());
        }
        QCOMPARE(direction.count(), 6);

        for (int frame = 0; frame < 23; ++frame) sampler.recordRenderedFrame();
        QVERIFY(QMetaObject::invokeMethod(&sampler, "sampleFramesPerSecond",
                                         Qt::DirectConnection));
        QCOMPARE(sampler.framesPerSecond(), 23);
        QCOMPARE(overlay.framesPerSecond(), 23);
        QCOMPARE(overlay.framesPerSecondText(), QStringLiteral("FPS: 23"));
        QVERIFY(QMetaObject::invokeMethod(&sampler, "sampleFramesPerSecond",
                                         Qt::DirectConnection));
        QCOMPARE(overlay.framesPerSecondText(), QStringLiteral("FPS: --"));

        sampler.setActive(false);
        overlay.setViewportActive(false);
        QCOMPARE(sampler.framesPerSecond(), -1);
        QCOMPARE(overlay.framesPerSecond(), -1);
        QVERIFY(!overlay.isVisible());
        sampler.setActive(true);
        overlay.setViewportActive(true);
        QVERIFY(overlay.isVisible());
    }

    void overlayUsesRealProjectionTransparentCompactGeometryAndNegativeHoverLabels()
    {
        QWidget host;
        host.resize(400, 300);
        WorkpieceViewportOverlay overlay(&host);
        overlay.syncGeometry(host.rect());
        overlay.setSceneAvailable(true);
        overlay.setViewportActive(true);
        VtkCameraViewState cameraState;
        cameraState.right = QVector3D(-1.0F, 0.0F, 0.0F);
        cameraState.up = QVector3D(0.0F, 1.0F, 0.0F);
        cameraState.azimuthDegrees = 0.0;
        cameraState.elevationDegrees = -90.0;
        overlay.setCameraViewState(cameraState);
        host.show();
        QTRY_VERIFY(overlay.isVisible());

        QCOMPARE(overlay.size(), QSize(132, 144));
        QCOMPARE(overlay.directionCenter(GeometryViewDirection::NegativeZ),
                 overlay.directionCenter(GeometryViewDirection::PositiveZ));
        QVERIFY(overlay.directionVisible(GeometryViewDirection::NegativeZ));
        QVERIFY(!overlay.directionVisible(GeometryViewDirection::PositiveZ));
        QVERIFY(!overlay.directionConnectsToOrigin(
            GeometryViewDirection::NegativeX));
        QVERIFY(!overlay.directionConnectsToOrigin(
            GeometryViewDirection::NegativeY));
        QVERIFY(!overlay.directionConnectsToOrigin(
            GeometryViewDirection::NegativeZ));

        QSignalSpy requested(&overlay,
                             &WorkpieceViewportOverlay::viewDirectionRequested);
        QTest::mouseClick(&overlay, Qt::LeftButton, Qt::NoModifier,
                          overlay.directionHitRect(
                              GeometryViewDirection::NegativeZ).center());
        QCOMPARE(requested.count(), 1);
        QCOMPARE(requested.first().first().value<GeometryViewDirection>(),
                 GeometryViewDirection::NegativeZ);

        QImage image(overlay.size(), QImage::Format_ARGB32_Premultiplied);
        image.fill(Qt::transparent);
        {
            QPainter painter(&image);
            overlay.render(&painter);
        }
        QCOMPARE(QColor::fromRgba(image.pixel(0, 0)).alpha(), 0);
        const QPoint negativeX = overlay.directionCenter(
            GeometryViewDirection::NegativeX).toPoint();
        const int sphereAlpha = QColor::fromRgba(image.pixel(negativeX)).alpha();
        QVERIFY(sphereAlpha > 0);
        QVERIFY(sphereAlpha < 255);

        QMouseEvent hoverEvent(QEvent::MouseMove, QPointF(negativeX),
                               QPointF(overlay.mapToGlobal(negativeX)),
                               Qt::NoButton, Qt::NoButton, Qt::NoModifier);
        QCoreApplication::sendEvent(&overlay, &hoverEvent);
        QCOMPARE(overlay.hoveredDirectionLabel(), QStringLiteral("-X"));
        QEvent leaveEvent(QEvent::Leave);
        QCoreApplication::sendEvent(&overlay, &leaveEvent);
        QVERIFY(overlay.hoveredDirectionLabel().isEmpty());
    }

    void keyboardCameraAndPresetViewsResetInteractionState()
    {
        GeometryViewport viewport;
        viewport.resize(800, 600);
        QVERIFY(!viewport.findChild<WorkpieceViewportOverlay *>());
        QVERIFY(viewport.setMesh(closedCubeMesh()));
        const double initialElevation = viewport.elevationDegrees();
        QSignalSpy cameraChanged(&viewport, &GeometryViewport::cameraChanged);
        QSignalSpy viewStateChanged(&viewport,
                                    &GeometryViewport::cameraViewStateChanged);

        QTest::keyClick(&viewport, Qt::Key_W);
        QCoreApplication::processEvents();
        QCOMPARE(viewport.elevationDegrees(), initialElevation + 5.0);
        QVERIFY(!viewport.sceneDiagnostics().geometryUsesWireframe);
        QTest::keyClick(&viewport, Qt::Key_S);
        QCOMPARE(viewport.elevationDegrees(), initialElevation);
        QTest::keyClick(&viewport, Qt::Key_Q);
        QCOMPARE(viewport.azimuthDegrees(), -50.0);
        QTest::keyClick(&viewport, Qt::Key_E);
        QCOMPARE(viewport.azimuthDegrees(), -45.0);
        QTest::keyClick(&viewport, Qt::Key_A);
        QCOMPARE(viewport.rollDegrees(), 5.0);
        QTest::keyClick(&viewport, Qt::Key_D);
        QCOMPARE(viewport.rollDegrees(), 0.0);

        for (int index = 0; index < 40; ++index) {
            QTest::keyClick(&viewport, Qt::Key_W);
            QTest::keyClick(&viewport, Qt::Key_Q);
            QTest::keyClick(&viewport, Qt::Key_A);
        }
        QVERIFY(viewport.elevationDegrees() > 180.0);
        QVERIFY(viewport.azimuthDegrees() < -180.0);
        QVERIFY(viewport.rollDegrees() > 180.0);

        const QVector3D beforePosition = viewport.cameraPosition();
        const QVector3D beforeFocal = viewport.cameraFocalPoint();
        QTest::keyClick(&viewport, Qt::Key_Right);
        const QVector3D positionDelta = viewport.cameraPosition() - beforePosition;
        const QVector3D focalDelta = viewport.cameraFocalPoint() - beforeFocal;
        QVERIFY(positionDelta.length() > 0.0F);
        QVERIFY((positionDelta - focalDelta).length() < 1.0e-5F);
        QVERIFY(!viewport.panOffset().isNull());

        QTest::keyClick(&viewport, Qt::Key_Space);
        QCOMPARE(viewport.azimuthDegrees(), -45.0);
        QCOMPARE(viewport.elevationDegrees(), 35.0);
        QCOMPARE(viewport.rollDegrees(), 0.0);
        QCOMPARE(viewport.zoomFactor(), 1.0);
        QCOMPARE(viewport.panOffset(), QPointF());

        const QVector<GeometryViewDirection> directions = {
            GeometryViewDirection::PositiveX,
            GeometryViewDirection::NegativeX,
            GeometryViewDirection::PositiveY,
            GeometryViewDirection::NegativeY,
            GeometryViewDirection::PositiveZ,
            GeometryViewDirection::NegativeZ
        };
        for (GeometryViewDirection direction : directions) {
            viewport.setPresetView(direction);
            QCOMPARE(viewport.panOffset(), QPointF());
            QCOMPARE(viewport.zoomFactor(), 1.0);
            QCOMPARE(viewport.rollDegrees(), 0.0);
            const QVector3D fromCenter = viewport.cameraPosition()
                                         - viewport.cameraFocalPoint();
            QVERIFY(fromCenter.length() > 0.0F);
            switch (direction) {
            case GeometryViewDirection::PositiveX: QVERIFY(fromCenter.x() > 0.0F); break;
            case GeometryViewDirection::NegativeX: QVERIFY(fromCenter.x() < 0.0F); break;
            case GeometryViewDirection::PositiveY: QVERIFY(fromCenter.y() > 0.0F); break;
            case GeometryViewDirection::NegativeY: QVERIFY(fromCenter.y() < 0.0F); break;
            case GeometryViewDirection::PositiveZ: QVERIFY(fromCenter.z() > 0.0F); break;
            case GeometryViewDirection::NegativeZ: QVERIFY(fromCenter.z() < 0.0F); break;
            }
        }
        viewport.setPresetView(GeometryViewDirection::NegativeZ);
        QVERIFY(viewport.cameraViewUp().y() < 0.0F);
        WorkpieceViewportOverlay overlay;
        overlay.setCameraViewState(viewport.cameraViewState());
        QCOMPARE(overlay.directionCenter(GeometryViewDirection::NegativeZ),
                 overlay.directionCenter(GeometryViewDirection::PositiveZ));
        QVERIFY(overlay.directionVisible(GeometryViewDirection::NegativeZ));
        QVERIFY(!overlay.directionVisible(GeometryViewDirection::PositiveZ));
        const QPointF negativeZCenter = overlay.directionCenter(
            GeometryViewDirection::NegativeZ);
        QVERIFY(overlay.directionCenter(GeometryViewDirection::PositiveX).x()
                > negativeZCenter.x());
        QVERIFY(overlay.directionCenter(GeometryViewDirection::PositiveY).y()
                > negativeZCenter.y());
        QVERIFY(cameraChanged.count() >= 13);
        QVERIFY(viewStateChanged.count() >= 13);
    }

    void contextSubmenuOwnsTrackballAndExplicitWireframeActions()
    {
        TaskExecutor executor;
        AppLogService log;
        AppStatusModel status(log);
        WorkpiecePreviewPage page(executor, status, log);
        page.resize(1200, 800);
        page.show();
        GeometryViewport &viewport = page.viewport();
        QVERIFY(viewport.setMesh(closedCubeMesh()));
        QCOMPARE(viewport.findChildren<QMenu *>().size(), 2);
        auto *menu = viewport.findChild<QMenu *>(
            QStringLiteral("geometryViewportContextMenu"));
        auto *displayMenu = viewport.findChild<QMenu *>(
            QStringLiteral("geometryDisplaySubmenu"));
        auto *action = viewport.findChild<QAction *>(
            QStringLiteral("geometryTrackballVisibilityAction"));
        auto *wireframe = viewport.findChild<QAction *>(
            QStringLiteral("geometryWireframeModeAction"));
        auto *faceSelection = viewport.findChild<QAction *>(
            QStringLiteral("geometryFaceSelectionAction"));
        auto *detailsSidebarAction = viewport.findChild<QAction *>(
            QStringLiteral("workpieceDetailsSidebarAction"));
        auto *detailsSidebar = page.findChild<QFrame *>(
            QStringLiteral("workpieceDetailPanel"));
        QVERIFY(menu);
        QVERIFY(displayMenu);
        QVERIFY(action);
        QVERIFY(wireframe);
        QVERIFY(faceSelection);
        QVERIFY(detailsSidebarAction);
        QVERIFY(detailsSidebar);
        QCOMPARE(menu->actions().size(), 1);
        QCOMPARE(menu->actions().first()->menu(), displayMenu);
        QVERIFY(action->isCheckable());
        QVERIFY(wireframe->isCheckable());
        QVERIFY(faceSelection->isCheckable());
        QCOMPARE(displayMenu->actions().size(), 4);
        QVERIFY(detailsSidebarAction->isCheckable());
        QVERIFY(!detailsSidebarAction->isChecked());
        QVERIFY(!detailsSidebar->isVisible());
        detailsSidebarAction->trigger();
        QVERIFY(detailsSidebarAction->isChecked());
        QVERIFY(detailsSidebar->isVisible());
        detailsSidebarAction->trigger();
        QVERIFY(!detailsSidebarAction->isChecked());
        QVERIFY(!detailsSidebar->isVisible());
        QVERIFY(viewport.faceSelectionEnabled());
        faceSelection->trigger();
        QVERIFY(!viewport.faceSelectionEnabled());
        faceSelection->trigger();
        QVERIFY(viewport.faceSelectionEnabled());

        QVERIFY(!viewport.trackballVisible());
        action->trigger();
        QVERIFY(viewport.trackballVisible());
        QCOMPARE(viewport.sceneDiagnostics().trackballActorCount, 4);
        QCOMPARE(viewport.trackballCenter(), QVector3D(0.0F, 0.0F, 0.0F));
        QVERIFY(viewport.trackballRadius() > 1.9);
        action->trigger();
        QVERIFY(!viewport.trackballVisible());
        QCOMPARE(viewport.sceneDiagnostics().trackballActorCount, 0);

        QVERIFY(!viewport.wireframeMode());
        QVERIFY(!viewport.sceneDiagnostics().geometryUsesWireframe);
        wireframe->trigger();
        QVERIFY(viewport.wireframeMode());
        QVERIFY(viewport.sceneDiagnostics().geometryUsesWireframe);
        QCOMPARE(viewport.sceneDiagnostics().geometryOpacity,
                 GeometryViewport::wireframeSurfaceOpacity());
        QCOMPARE(viewport.sceneDiagnostics().wireframeActorCount, 1);
        QVERIFY(viewport.sceneDiagnostics().wireframeLineCount > 0);
        QVERIFY(viewport.sceneDiagnostics().wireframeLineCount
                < closedCubeMesh().triangles.size() * 3);
        QCOMPARE(GeometryViewport::wireframeTargetTriangleCount(), 400);
        QTest::keyClick(&viewport, Qt::Key_W);
        QCoreApplication::processEvents();
        QVERIFY(viewport.sceneDiagnostics().geometryUsesWireframe);
        wireframe->trigger();
        QVERIFY(!viewport.wireframeMode());
        QVERIFY(!viewport.sceneDiagnostics().geometryUsesWireframe);
        QCOMPARE(viewport.sceneDiagnostics().geometryOpacity, 1.0);
        QCOMPARE(viewport.sceneDiagnostics().wireframeActorCount, 0);
        QCOMPARE(viewport.findChildren<QMenu *>().size(), 2);
    }

    void sparseWireframeRetainsCurvedSurfaceTopology()
    {
        const MeshData curved = curvedCylinderMesh();
        QVERIFY(curved.triangles.size()
                > GeometryViewport::wireframeTargetTriangleCount());
        GeometryViewport viewport;
        QVERIFY(viewport.setMesh(curved));
        viewport.setWireframeMode(true);
        QVERIFY(viewport.sceneDiagnostics().geometryUsesWireframe);
        QVERIFY2(viewport.sceneDiagnostics().wireframeLineCount > 300,
                 qPrintable(QStringLiteral("wireframe lines=%1, source triangles=%2")
                     .arg(viewport.sceneDiagnostics().wireframeLineCount)
                     .arg(curved.triangles.size())));
        QVERIFY(viewport.sceneDiagnostics().wireframeLineCount < curved.triangles.size());
        QCOMPARE(viewport.sceneDiagnostics().geometryOpacity,
                 GeometryViewport::wireframeSurfaceOpacity());

        const QString capturePath =
            qEnvironmentVariable("NEWVISI_VTK_CAPTURE_DIR");
        if (QGuiApplication::platformName() != QStringLiteral("offscreen")
            && !capturePath.isEmpty()) {
            viewport.resize(960, 640);
            viewport.show();
            QTRY_VERIFY_WITH_TIMEOUT(viewport.contextGeneration() > 0, 5000);
            viewport.setPresetView(GeometryViewDirection::NegativeZ);
            for (int index = 0; index < 3; ++index) {
                QTest::keyClick(&viewport, Qt::Key_W);
                QTest::keyClick(&viewport, Qt::Key_A);
            }
            const quint64 beforeCaptureFrame = viewport.renderedFrameCount();
            viewport.requestRender();
            QTRY_VERIFY_WITH_TIMEOUT(
                viewport.renderedFrameCount() > beforeCaptureFrame, 5000);
            QTest::qWait(50);
            QDir().mkpath(capturePath);
            const QImage capture = viewport.grabFramebuffer();
            QVERIFY(!capture.isNull());
            bool hasVisibleWirePixel = false;
            for (int y = 0; y < capture.height() && !hasVisibleWirePixel; y += 4) {
                for (int x = 0; x < capture.width(); x += 4) {
                    if (capture.pixelColor(x, y).lightness() > 40) {
                        hasVisibleWirePixel = true;
                        break;
                    }
                }
            }
            QVERIFY(hasVisibleWirePixel);
            QVERIFY(capture.save(QDir(capturePath).filePath(
                QStringLiteral("curved-sparse-wireframe-960x640.png"))));
        }
    }

    void pointCloudClickReportsUnsupportedWithoutFakeSelection()
    {
        PointCloudData cloud;
        cloud.points = {QVector3D(0.0F, 0.0F, 0.0F),
                        QVector3D(1.0F, 0.0F, 0.0F),
                        QVector3D(0.0F, 1.0F, 0.0F)};
        GeometryViewport viewport;
        QVERIFY(viewport.setPointCloud(cloud));
        QSignalSpy selection(&viewport, &GeometryViewport::faceSelectionChanged);
        QTest::mouseClick(&viewport, Qt::LeftButton, Qt::NoModifier,
                          viewport.rect().center());
        QCOMPARE(selection.count(), 1);
        QCOMPARE(selection.first().at(1).toInt(), 0);
        QVERIFY(selection.first().at(2).toString().contains(QStringLiteral("点云")));
        QCOMPARE(viewport.selectedFaceCount(), 0);
    }

    void pointCloudLayerOwnsDataAndReportsDiagnosticsWithoutPage()
    {
        vtkNew<vtkRenderer> renderer;
        VtkPointCloudLayer layer;
        layer.attach(renderer);

        PointCloudData cloud;
        cloud.points = {QVector3D(-1.0F, 2.0F, 3.0F),
                        QVector3D(4.0F, -5.0F, 6.0F)};
        QVERIFY(layer.setData(cloud));
        const VtkPointCloudLayerDiagnostics plain = layer.diagnostics();
        QCOMPARE(plain.pointCount, 2);
        QCOMPARE(plain.actorCount, 1);
        QVERIFY(plain.attached);
        QVERIFY(!plain.hasColors);
        QCOMPARE(plain.pointSize, 2.0);
        QCOMPARE(plain.boundsMinimum, QVector3D(-1.0F, -5.0F, 3.0F));
        QCOMPARE(plain.boundsMaximum, QVector3D(4.0F, 2.0F, 6.0F));

        cloud.colors = {QColor(Qt::red), QColor(Qt::green)};
        QVERIFY(layer.setData(cloud));
        QVERIFY(layer.diagnostics().hasColors);
        layer.clear();
        QCOMPARE(layer.diagnostics().actorCount, 0);
        QVERIFY(layer.diagnostics().attached == false);
    }

    void interactionControllerDrivesCameraAndSelectionWithoutWidget()
    {
        vtkNew<vtkRenderer> renderer;
        WorkpieceGeometryScene scene(renderer);
        scene.setMesh(closedCubeMesh());
        WorkpieceInteractionController interaction(renderer, &scene);

        QVERIFY(interaction.resetCamera().cameraChanged);
        QCOMPARE(interaction.state().elevationDegrees, 35.0);
        const QVector3D beforePosition = interaction.state().cameraPosition;
        const WorkpieceInteractionResult pitch = interaction.handleKey(
            WorkpieceInteractionKey::PitchUp, 600);
        QVERIFY(pitch.handled);
        QVERIFY(pitch.renderRequested);
        QCOMPARE(interaction.state().elevationDegrees, 40.0);
        QVERIFY(interaction.state().cameraPosition != beforePosition);

        QVERIFY(interaction.setPresetView(
            GeometryViewDirection::NegativeZ).handled);
        QVERIFY(interaction.state().cameraViewUp.y() < 0.0F);

        interaction.pointerPress(WorkpiecePointerButton::Left, false,
                                 QPoint(10, 10), QPointF(-1.0, -1.0));
        const WorkpieceInteractionResult missed = interaction.pointerRelease(
            WorkpiecePointerButton::Left, QPoint(10, 10),
            QPointF(-1.0, -1.0), 10);
        QVERIFY(missed.selectionChanged);
        QCOMPARE(missed.selectedCellCount, 0);
        QVERIFY(missed.selectionMessage.contains(QStringLiteral("未拾取")));
        interaction.shutdown();
    }

    void workpieceSceneOwnsActorsAndDiagnosticsWithoutViewport()
    {
        vtkNew<vtkRenderer> renderer;
        WorkpieceGeometryScene scene(renderer);
        scene.setMesh(closedCubeMesh());
        QCOMPARE(scene.diagnostics().geometryActorCount, 1);

        scene.setTrackballVisible(true);
        QCOMPARE(scene.diagnostics().trackballActorCount, 4);
        scene.setWireframeMode(true);
        QVERIFY(scene.diagnostics().geometryUsesWireframe);
        QVERIFY(scene.diagnostics().wireframeLineCount > 0);

        WeldSeam weld;
        weld.points = {QVector3D(-0.5F, 0.0F, 0.0F),
                       QVector3D(0.5F, 0.0F, 0.0F)};
        scene.setWelds({weld});
        QVERIFY(scene.showAllWelds());
        QCOMPARE(scene.diagnostics().weldActorCount, 1);

        scene.setSelectedCellIds({0, 1});
        QCOMPARE(scene.diagnostics().selectedCellIds, QVector<int>({0, 1}));
        QVERIFY(scene.diagnostics().selectionUsesSurface);
        scene.clear();
        QCOMPARE(scene.diagnostics().geometryActorCount, 0);
        QCOMPARE(scene.sceneKind(), WorkpieceSceneKind::None);
    }

    void stlUsesSampledPcdCoordinateFrame()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString stl = directory.filePath(QStringLiteral("Fixture.stl"));
        const QString pcd = directory.filePath(QStringLiteral("Fixture.sampled.pcd"));
        QVERIFY(writeFile(stl, validStl()));
        QVERIFY(writeFile(pcd, offsetPcd()));

        GeometryService geometry;
        MeshData mesh;
        QVERIFY(geometry.loadStl(stl, mesh));
        const OperationResult aligned = geometry.alignStlMeshToReference(stl, mesh);
        QVERIFY2(aligned.ok, qPrintable(aligned.message));
        QCOMPARE(mesh.boundsMin, QVector3D(-10.0F, -20.0F, -5.0F));
        QCOMPARE(mesh.boundsMax, QVector3D(10.0F, 0.0F, -5.0F));
        QCOMPARE(aligned.details.value(QStringLiteral("alignmentSource")).toString(),
                 QStringLiteral("Fixture.sampled.pcd"));
        QCOMPARE(aligned.details.value(QStringLiteral("translationX")).toFloat(), -10.0F);
        QCOMPARE(aligned.details.value(QStringLiteral("translationY")).toFloat(), -20.0F);
        QCOMPARE(aligned.details.value(QStringLiteral("translationZ")).toFloat(), -5.0F);

        const QDir legacyRoot(qEnvironmentVariable("NEWVISI_LEGACY_ROOT"));
        const QString realStl = legacyRoot.filePath(
            QStringLiteral("resources/stl/减速机支座B(2).STL"));
        if (QFileInfo::exists(realStl)) {
            MeshData realMesh;
            QVector<WeldSeam> realWelds;
            QVERIFY(geometry.loadStl(realStl, realMesh));
            WorkpieceDataService workpieces;
            QVERIFY(workpieces.loadWeldSidecar(
                workpieces.weldSidecarPath(realStl), realWelds));
            const OperationResult realAligned = geometry.alignStlMeshToReference(
                realStl, realMesh, realWelds);
            QVERIFY2(realAligned.ok, qPrintable(realAligned.message));
            QCOMPARE(realAligned.details.value(QStringLiteral("alignmentSource")).toString(),
                     QStringLiteral("减速机支座B(2).sampled.pcd"));
            QVERIFY(qAbs(realMesh.boundsMin.x() + 107.5F) < 0.001F);
            QVERIFY(qAbs(realMesh.boundsMin.y() + 114.75F) < 0.001F);
            QVERIFY(qAbs(realMesh.boundsMin.z() + 15.875F) < 0.001F);
            for (const WeldSeam &seam : realWelds) {
                for (const QVector3D &point : seam.points) {
                    QVERIFY(point.x() >= realMesh.boundsMin.x() - 0.001F);
                    QVERIFY(point.x() <= realMesh.boundsMax.x() + 0.001F);
                    QVERIFY(point.y() >= realMesh.boundsMin.y() - 0.001F);
                    QVERIFY(point.y() <= realMesh.boundsMax.y() + 0.001F);
                    QVERIFY(point.z() >= realMesh.boundsMin.z() - 0.001F);
                    QVERIFY(point.z() <= realMesh.boundsMax.z() + 0.001F);
                }
            }
        }
    }

    void asciiPcdParserKeepsInteractiveLoadBudget()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        constexpr int pointCount = 183714;
        const QDir legacyRoot(qEnvironmentVariable("NEWVISI_LEGACY_ROOT"));
        QString path = legacyRoot.filePath(
            QStringLiteral("resources/stl/减速机支座B(2).sampled.pcd"));
        if (!QFileInfo::exists(path)) {
            QByteArray contents;
            contents.reserve(6 * 1024 * 1024);
            contents += "VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\n";
            contents += "COUNT 1 1 1\nWIDTH " + QByteArray::number(pointCount)
                        + "\nHEIGHT 1\nPOINTS " + QByteArray::number(pointCount)
                        + "\nDATA ascii\n";
            for (int index = 0; index < pointCount; ++index) {
                contents += QByteArray::number(index % 400) + ' ';
                contents += QByteArray::number((index / 400) % 400) + ' ';
                contents += QByteArray::number(index % 97) + "\n";
            }
            path = directory.filePath(QStringLiteral("LargeAscii.pcd"));
            QVERIFY(writeFile(path, contents));
        }

        GeometryService geometry;
        PointCloudData cloud;
        QElapsedTimer timer;
        timer.start();
        const OperationResult loaded = geometry.loadPcd(path, cloud, 600000);
        const qint64 elapsedMs = timer.elapsed();
        QVERIFY2(loaded.ok, qPrintable(loaded.message));
        QCOMPARE(cloud.points.size(), pointCount);
        QVERIFY2(elapsedMs < 2500,
                 qPrintable(QStringLiteral("18 万点 ASCII PCD 解析耗时 %1 ms").arg(elapsedMs)));
        qInfo("ASCII PCD %d points parsed in %lld ms", pointCount,
              static_cast<long long>(elapsedMs));
    }

    void controllerLoadsBothFormatsAndHandlesSidecarBoundaries()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString stl = directory.filePath(QStringLiteral("NoSidecar.stl"));
        const QString pcd = directory.filePath(QStringLiteral("Cloud.pcd"));
        QVERIFY(writeFile(stl, validStl()));
        QVERIFY(writeFile(pcd, validPcd()));

        TaskExecutor executor;
        GeometryViewport viewport;
        WorkpiecePreviewController controller(executor, viewport);
        QSignalSpy completed(&controller, &WorkpiecePreviewController::loadCompleted);

        QVERIFY(controller.loadWorkpiece(stl));
        QTRY_COMPARE_WITH_TIMEOUT(completed.count(), 1, 5000);
        QCOMPARE(viewport.sceneKind(), GeometryViewport::SceneKind::Mesh);
        QVERIFY(viewport.usesVtkRenderWindow());
        QVERIFY(viewport.renderWindowIdentity() != 0);
        QCOMPARE(viewport.sceneDiagnostics().geometryActorCount, 1);
        QCOMPARE(controller.loadedPath(), QFileInfo(stl).absoluteFilePath());
        QVERIFY(controller.welds().isEmpty());
        QVERIFY(completed.last().at(0).value<OperationResult>().ok);

        const QString sidecar = directory.filePath(QStringLiteral("NoSidecar.welds.json"));
        QVERIFY(writeFile(sidecar, QByteArrayLiteral(R"({"unit":"mm","welds":[]})")));
        QVERIFY(controller.loadWorkpiece(stl));
        QTRY_COMPARE_WITH_TIMEOUT(completed.count(), 2, 5000);
        const OperationResult emptyResult = completed.last().at(0).value<OperationResult>();
        QVERIFY(emptyResult.ok);
        QVERIFY(emptyResult.details.contains(QStringLiteral("weldWarning")));
        QVERIFY(controller.welds().isEmpty());

        QVERIFY(writeFile(sidecar, QByteArrayLiteral("{broken")));
        QVERIFY(controller.loadWorkpiece(stl));
        QTRY_COMPARE_WITH_TIMEOUT(completed.count(), 3, 5000);
        const OperationResult invalidResult = completed.last().at(0).value<OperationResult>();
        QVERIFY(invalidResult.ok);
        QVERIFY(invalidResult.message.contains(QStringLiteral("焊缝文件无效")));
        QCOMPARE(viewport.sceneKind(), GeometryViewport::SceneKind::Mesh);

        QVERIFY(writeFile(directory.filePath(QStringLiteral("Cloud.welds.json")),
                          validWelds()));
        QVERIFY(controller.loadWorkpiece(pcd));
        QTRY_COMPARE_WITH_TIMEOUT(completed.count(), 4, 5000);
        QCOMPARE(viewport.sceneKind(), GeometryViewport::SceneKind::PointCloud);
        QCOMPARE(viewport.sceneDiagnostics().geometryActorCount, 1);
        QCOMPARE(controller.welds().size(), 2);
        QCOMPARE(viewport.weldCount(), 2);
    }

    void switchingWorkpiecesRejectsStaleLoadAndWeldCommandsCycle()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString first = directory.filePath(QStringLiteral("First.stl"));
        const QString second = directory.filePath(QStringLiteral("Second.pcd"));
        QVERIFY(writeFile(first, validStl()));
        QVERIFY(writeFile(second, validPcd()));
        QVERIFY(writeFile(directory.filePath(QStringLiteral("Second.welds.json")),
                          validWelds()));

        TaskExecutor executor;
        GeometryViewport viewport;
        WorkpiecePreviewController controller(executor, viewport);
        QSignalSpy completed(&controller, &WorkpiecePreviewController::loadCompleted);
        QVERIFY(controller.loadWorkpiece(first));
        QVERIFY(controller.loadWorkpiece(second));
        QTRY_COMPARE_WITH_TIMEOUT(completed.count(), 1, 5000);
        QCOMPARE(controller.loadedPath(), QFileInfo(second).absoluteFilePath());
        QCOMPARE(viewport.sceneKind(), GeometryViewport::SceneKind::PointCloud);

        QVERIFY(controller.highlight(0));
        QCOMPARE(controller.currentWeldIndex(), 0);
        QCOMPARE(viewport.highlightedWeldIndex(), 0);
        QCOMPARE(viewport.weldDisplayMode(), GeometryViewport::WeldDisplayMode::Selected);
        QCOMPARE(viewport.sceneDiagnostics().weldActorCount, 1);
        QVERIFY(controller.highlightNext());
        QCOMPARE(controller.currentWeldIndex(), 1);
        QVERIFY(controller.highlightNext());
        QCOMPARE(controller.currentWeldIndex(), 0);
        QVERIFY(controller.showAll());
        QCOMPARE(viewport.weldDisplayMode(), GeometryViewport::WeldDisplayMode::All);
        QCOMPARE(viewport.sceneDiagnostics().weldActorCount, 2);
        QVERIFY(controller.hideWelds());
        QCOMPARE(viewport.weldDisplayMode(), GeometryViewport::WeldDisplayMode::Hidden);
        QCOMPARE(viewport.sceneDiagnostics().weldActorCount, 0);
        controller.shutdown();
        controller.shutdown();
        QVERIFY(controller.isShutdown());
        QVERIFY(!viewport.isShutdown());
        QVERIFY(viewport.usesVtkRenderWindow());
        viewport.shutdown();
        QVERIFY(viewport.isShutdown());
        QVERIFY(!viewport.usesVtkRenderWindow());
    }

    void controllerRejectsQueuedLoadCompletionWithoutClosingBorrowedViewport()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString stl = directory.filePath(QStringLiteral("Late.stl"));
        QVERIFY(writeFile(stl, validStl()));

        TaskExecutor executor;
        GeometryViewport viewport;
        WorkpiecePreviewController controller(executor, viewport);
        QSignalSpy completed(&controller,
                             &WorkpiecePreviewController::loadCompleted);
        QVERIFY(controller.loadWorkpiece(stl));
        controller.cancelPendingLoad();
        QTest::qWait(100);
        QCOMPARE(completed.count(), 0);
        QCOMPARE(viewport.sceneKind(), GeometryViewport::SceneKind::None);

        QVERIFY(controller.loadWorkpiece(stl));
        controller.shutdown();
        QTest::qWait(100);
        QCoreApplication::processEvents();

        QVERIFY(controller.isShutdown());
        QCOMPARE(completed.count(), 0);
        QCOMPARE(viewport.sceneKind(), GeometryViewport::SceneKind::None);
        QVERIFY(!viewport.isShutdown());
        QVERIFY(viewport.usesVtkRenderWindow());
    }

    void pageOwnsFinalShutdownOrderBeforeFirstShow()
    {
        TaskExecutor executor;
        AppLogService log;
        AppStatusModel status(log);
        WorkpiecePreviewPage page(executor, status, log);
        auto *menu = page.findChild<QMenu *>(
            QStringLiteral("geometryViewportContextMenu"));
        WorkpieceViewportPresenter *viewportPresenter = &page.viewportPresenter();
        WorkpieceViewportOverlay *overlay = viewportPresenter->overlay();
        FrameRateSampler *frameRateSampler = viewportPresenter->frameRateSampler();
        QLabel *placeholder = viewportPresenter->placeholderLabel();
        QVERIFY(menu);
        QVERIFY(overlay);
        QVERIFY(frameRateSampler);
        QVERIFY(placeholder);
        const auto sidebarPresenters =
            page.findChildren<WorkpiecePreviewSidebarPresenter *>();
        QCOMPARE(sidebarPresenters.size(), 1);
        QCOMPARE(page.findChildren<WorkpieceViewportPresenter *>().size(), 1);
        QCOMPARE(page.viewport().findChildren<WorkpieceViewportOverlay *>().size(), 1);
        QCOMPARE(viewportPresenter->findChildren<FrameRateSampler *>().size(), 1);
        QCOMPARE(overlay->parentWidget(), &page.viewport());
        QCOMPARE(placeholder->parentWidget(), &page.viewport());
        QCOMPARE(sidebarPresenters.first()->parent(), &page);
        QCOMPARE(viewportPresenter->parent(), &page);
        QCOMPARE(frameRateSampler->parent(), viewportPresenter);
        QCOMPARE(placeholder->text(), QStringLiteral("请选择 STL 或 PCD 工件"));
        QVERIFY(!placeholder->isHidden());
        QVERIFY(page.viewport().setMesh(closedCubeMesh()));
        QVERIFY(placeholder->isHidden());
        page.viewport().clearScene();
        QVERIFY(!placeholder->isHidden());
        QVERIFY(page.viewport().usesVtkRenderWindow());

        page.shutdown();
        page.shutdown();

        QVERIFY(page.isShutdown());
        QVERIFY(page.controller().isShutdown());
        QVERIFY(viewportPresenter->isShutdown());
        QVERIFY(frameRateSampler->isShutdown());
        QVERIFY(!frameRateSampler->isTimerActive());
        QVERIFY(!overlay->isVisible());
        QVERIFY(page.viewport().isShutdown());
        QVERIFY(!page.viewport().usesVtkRenderWindow());
        QVERIFY(!menu->isVisible());
    }

    void pageOwnsUiStateAndEscBackWithoutParsingJson()
    {
        QTemporaryDir directory;
        QVERIFY(directory.isValid());
        const QString stl = directory.filePath(QStringLiteral("Fixture.stl"));
        QVERIFY(writeFile(stl, validStl()));
        QVERIFY(writeFile(directory.filePath(QStringLiteral("Fixture.welds.json")),
                          validWelds()));

        TaskExecutor executor;
        AppLogService log;
        AppStatusModel status(log);
        WorkpiecePreviewPage page(executor, status, log);
        auto *previewUser = page.findChild<QLabel *>(
            QStringLiteral("previewUserLabel"));
        auto *previewTime = page.findChild<QLabel *>(
            QStringLiteral("previewTimeLabel"));
        QVERIFY(previewUser);
        QVERIFY(previewTime);
        page.ensurePolished();
        previewUser->ensurePolished();
        previewTime->ensurePolished();
        QCOMPARE(previewUser->palette().color(QPalette::WindowText),
                 QColor(Qt::white));
        QCOMPARE(previewTime->palette().color(QPalette::WindowText),
                 QColor(Qt::white));
        QSignalSpy completed(&page.controller(),
                             &WorkpiecePreviewController::loadCompleted);
        QVERIFY(page.presentWorkpiece(stl));
        QTRY_COMPARE_WITH_TIMEOUT(completed.count(), 1, 5000);

        auto *combo = page.findChild<QComboBox *>(QStringLiteral("previewWeldCombo"));
        auto *title = page.findChild<QLabel *>(QStringLiteral("previewWorkpieceTitle"));
        auto *sidecar = page.findChild<QLabel *>(QStringLiteral("previewSidecarValue"));
        auto *next = page.findChild<QPushButton *>(QStringLiteral("previewNextButton"));
        auto *showAll = page.findChild<QPushButton *>(QStringLiteral("previewShowAllButton"));
        auto *hide = page.findChild<QPushButton *>(QStringLiteral("previewHideButton"));
        QVERIFY(combo);
        QVERIFY(title);
        QVERIFY(sidecar);
        QVERIFY(next);
        QVERIFY(showAll);
        QVERIFY(hide);
        QCOMPARE(combo->count(), 2);
        QCOMPARE(title->text(), QStringLiteral("Fixture"));
        QCOMPARE(sidecar->text(), QStringLiteral("Fixture.welds.json"));
        QVERIFY(next->isEnabled());
        next->click();
        QCOMPARE(page.controller().currentWeldIndex(), 0);
        showAll->click();
        QCOMPARE(page.viewport().weldDisplayMode(),
                 GeometryViewport::WeldDisplayMode::All);
        hide->click();
        QCOMPARE(page.viewport().weldDisplayMode(),
                 GeometryViewport::WeldDisplayMode::Hidden);

        QSignalSpy back(&page, &WorkpiecePreviewPage::backRequested);
        page.show();
        QVERIFY(page.onPageActivated());
        QTest::keyClick(&page.viewport(), Qt::Key_Escape);
        QTRY_COMPARE(back.count(), 1);
        page.onPageDeactivated();
        QCOMPARE(page.activationCount(), 1);
        QCOMPARE(page.deactivationCount(), 1);
    }

    void rootStackKeepsViewportIdentityAcrossFiftyCycles()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        QVERIFY(resources.isValid());
        QVERIFY(runtime.isValid());
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);
        WorkpiecePreviewPage *page = window.workpiecePreviewPage();
        QVERIFY(page);
        GeometryViewport *viewport = &page->viewport();
        WorkpieceViewportPresenter *viewportPresenter = &page->viewportPresenter();
        WorkpieceViewportOverlay *overlay = viewportPresenter->overlay();
        FrameRateSampler *frameRateSampler = viewportPresenter->frameRateSampler();
        QWidget *pageParent = page->parentWidget();
        QWidget *viewportParent = viewport->parentWidget();
        const quintptr renderSurface = viewport->renderSurfaceIdentity();
        const quintptr renderWindow = viewport->renderWindowIdentity();
        QVERIFY(viewport->usesVtkRenderWindow());
        QVERIFY(renderWindow != 0);
        QVERIFY(viewportPresenter);
        QVERIFY(overlay);
        QVERIFY(frameRateSampler);
        QVERIFY(viewport->setMesh(closedCubeMesh()));
        const bool nativePlatform = QGuiApplication::platformName()
                                        != QStringLiteral("offscreen");
        QOpenGLContext *openGlContext = nullptr;
        quint64 contextGeneration = 0;
        WId viewportWindowId = 0;
        if (nativePlatform) window.show();

        for (int cycle = 0; cycle < 50; ++cycle) {
            QVERIFY(window.showWorkpiecePreview());
            QVERIFY(window.isWorkpiecePreviewVisible());
            if (nativePlatform) {
                QCoreApplication::processEvents();
                QTRY_VERIFY(frameRateSampler->isTimerActive());
                if (cycle == 0) {
                    QTRY_VERIFY_WITH_TIMEOUT(viewport->contextGeneration() > 0, 3000);
                    openGlContext = viewport->context();
                    contextGeneration = viewport->contextGeneration();
                    viewportWindowId = viewport->winId();
                    QVERIFY(openGlContext);
                }
                QCOMPARE(viewport->context(), openGlContext);
                QCOMPARE(viewport->contextGeneration(), contextGeneration);
                QCOMPARE(viewport->winId(), viewportWindowId);
            }
            QVERIFY(window.showMainShell());
            QVERIFY(!window.isWorkpiecePreviewVisible());
            QCOMPARE(window.workpiecePreviewPage(), page);
            QCOMPARE(&page->viewport(), viewport);
            QCOMPARE(&page->viewportPresenter(), viewportPresenter);
            QCOMPARE(viewportPresenter->overlay(), overlay);
            QCOMPARE(viewportPresenter->frameRateSampler(), frameRateSampler);
            QCOMPARE(page->parentWidget(), pageParent);
            QCOMPARE(viewport->parentWidget(), viewportParent);
            QCOMPARE(viewport->renderSurfaceIdentity(), renderSurface);
            QCOMPARE(viewport->renderWindowIdentity(), renderWindow);
            QVERIFY(!frameRateSampler->isTimerActive());
        }
        QCOMPARE(page->activationCount(), 50);
        QCOMPARE(page->deactivationCount(), 50);
    }

    void nativeOverlayContextMenuPickerAndFrameRateShareOneRenderSurface()
    {
        if (QGuiApplication::platformName() == QStringLiteral("offscreen")) {
            QSKIP("VTK picking and native child overlays require a real Windows OpenGL surface.");
        }

        TaskExecutor executor;
        AppLogService log;
        AppStatusModel status(log);
        WorkpiecePreviewPage page(executor, status, log);
        page.resize(960, 640);
        page.show();
        GeometryViewport &viewport = page.viewport();
        WorkpieceViewportPresenter &viewportPresenter = page.viewportPresenter();
        QTRY_VERIFY_WITH_TIMEOUT(viewport.contextGeneration() > 0, 5000);
        QVERIFY(viewport.setMesh(closedCubeMesh()));
        QTRY_VERIFY_WITH_TIMEOUT(viewport.renderedFrameCount() > 0, 5000);
        QVERIFY(viewportPresenter.overlay());
        QVERIFY(viewportPresenter.overlay()->isVisible());

        const double elevationBeforeW = viewport.elevationDegrees();
        QTest::keyClick(&viewport, Qt::Key_W);
        QTRY_COMPARE(viewport.elevationDegrees(), elevationBeforeW + 5.0);
        QVERIFY(!viewport.wireframeMode());
        QVERIFY(!viewport.sceneDiagnostics().geometryUsesWireframe);
        QTest::keyClick(&viewport, Qt::Key_A);
        QCOMPARE(viewport.rollDegrees(), 5.0);
        QTest::keyClick(&viewport, Qt::Key_D);
        QCOMPARE(viewport.rollDegrees(), 0.0);
        for (int index = 0; index < 40; ++index) {
            QTest::keyClick(&viewport, Qt::Key_W);
        }
        QVERIFY(viewport.elevationDegrees() > 180.0);
        QTest::keyClick(&viewport, Qt::Key_Space);
        QCOMPARE(viewport.azimuthDegrees(), -45.0);
        QCOMPARE(viewport.elevationDegrees(), 35.0);
        QCOMPARE(viewport.rollDegrees(), 0.0);
        QCOMPARE(viewport.panOffset(), QPointF());

        viewport.setPresetView(GeometryViewDirection::PositiveZ);
        QTRY_VERIFY_WITH_TIMEOUT(viewport.renderedFrameCount() > 1, 5000);

        QSignalSpy selection(&viewport, &GeometryViewport::faceSelectionChanged);
        QTest::mouseClick(&viewport, Qt::LeftButton, Qt::NoModifier,
                          viewport.rect().center());
        QTRY_VERIFY_WITH_TIMEOUT(selection.count() > 0, 3000);
        QCOMPARE(viewport.selectedFaceCount(), 2);
        QCOMPARE(selection.last().at(1).toInt(), 2);
        QVERIFY(viewport.sceneDiagnostics().selectionUsesSurface);

        const double elevationBeforeSelectedW = viewport.elevationDegrees();
        QTest::keyClick(&viewport, Qt::Key_W);
        QTRY_COMPARE(viewport.elevationDegrees(), elevationBeforeSelectedW + 5.0);
        QCOMPARE(viewport.selectedFaceCount(), 2);
        QVERIFY(viewport.sceneDiagnostics().selectionUsesSurface);
        QVERIFY(!viewport.wireframeMode());
        QVERIFY(!viewport.sceneDiagnostics().geometryUsesWireframe);

        const quint64 wireframeStart = viewport.renderedFrameCount();
        viewport.setWireframeMode(true);
        QTRY_VERIFY_WITH_TIMEOUT(
            viewport.renderedFrameCount() > wireframeStart, 5000);
        QVERIFY(viewport.sceneDiagnostics().geometryUsesWireframe);
        QCOMPARE(viewport.selectedFaceCount(), 2);

        const QPoint blank(viewport.width() - 8, viewport.height() - 8);
        QTest::mouseClick(&viewport, Qt::LeftButton, Qt::NoModifier, blank);
        QCOMPARE(viewport.selectedFaceCount(), 0);
        QVERIFY(selection.last().at(2).toString().contains(QStringLiteral("未拾取")));

        const int selectionMessagesBeforeWireframePick = selection.count();
        QTest::mouseClick(&viewport, Qt::LeftButton, Qt::NoModifier,
                          viewport.rect().center());
        QTRY_VERIFY_WITH_TIMEOUT(
            selection.count() > selectionMessagesBeforeWireframePick, 3000);
        QCOMPARE(viewport.selectedFaceCount(), 2);
        QCOMPARE(selection.last().at(1).toInt(), 2);
        viewport.clearFaceSelection();
        viewport.setWireframeMode(false);
        QVERIFY(!viewport.sceneDiagnostics().geometryUsesWireframe);

        auto *faceSelectionAction = viewport.findChild<QAction *>(
            QStringLiteral("geometryFaceSelectionAction"));
        QVERIFY(faceSelectionAction);
        faceSelectionAction->trigger();
        QVERIFY(!viewport.faceSelectionEnabled());
        const int selectionMessagesWhileDisabled = selection.count();
        QTest::mouseClick(&viewport, Qt::LeftButton, Qt::NoModifier,
                          viewport.rect().center());
        QCOMPARE(selection.count(), selectionMessagesWhileDisabled);
        QCOMPARE(viewport.selectedFaceCount(), 0);
        faceSelectionAction->trigger();
        QVERIFY(viewport.faceSelectionEnabled());

        const int selectionMessagesBeforeDrag = selection.count();
        const QPoint center = viewport.rect().center();
        QTest::mousePress(&viewport, Qt::LeftButton, Qt::NoModifier, center);
        QTest::mouseMove(&viewport, center + QPoint(80, 30), 10);
        QTest::mouseRelease(&viewport, Qt::LeftButton, Qt::NoModifier,
                            center + QPoint(80, 30));
        QCOMPARE(viewport.selectedFaceCount(), 0);
        QCOMPARE(selection.count(), selectionMessagesBeforeDrag);

        auto *menu = viewport.findChild<QMenu *>(
            QStringLiteral("geometryViewportContextMenu"));
        auto *action = viewport.findChild<QAction *>(
            QStringLiteral("geometryTrackballVisibilityAction"));
        QVERIFY(menu);
        QVERIFY(action);
        const double zoomBeforeModelDrag = viewport.zoomFactor();
        QTest::mousePress(&viewport, Qt::RightButton, Qt::NoModifier, center);
        QTest::mouseMove(&viewport, center + QPoint(0, 45), 10);
        QTest::mouseRelease(&viewport, Qt::RightButton, Qt::NoModifier,
                            center + QPoint(0, 45));
        QVERIFY(viewport.zoomFactor() != zoomBeforeModelDrag);
        QVERIFY(!menu->isVisible());
        QTest::mouseClick(&viewport, Qt::RightButton, Qt::NoModifier, blank);
        QTRY_VERIFY(menu->isVisible());
        action->trigger();
        QVERIFY(viewport.trackballVisible());
        QCOMPARE(viewport.sceneDiagnostics().trackballActorCount, 4);
        menu->hide();
        QTest::mouseClick(&viewport, Qt::RightButton, Qt::NoModifier, blank);
        QTRY_VERIFY(menu->isVisible());
        QCOMPARE(viewport.findChildren<QMenu *>().size(), 2);
        menu->hide();

        const quint64 beforeFrame = viewport.renderedFrameCount();
        viewport.requestRender();
        QTRY_VERIFY_WITH_TIMEOUT(viewport.renderedFrameCount() > beforeFrame, 5000);
        if (viewportPresenter.frameRateSampler()->framesPerSecond() <= 0) {
            QVERIFY(QMetaObject::invokeMethod(viewportPresenter.frameRateSampler(),
                                             "sampleFramesPerSecond",
                                             Qt::DirectConnection));
        }
        QVERIFY(viewportPresenter.frameRateSampler()->framesPerSecond() > 0);
        viewport.hide();
        QCoreApplication::processEvents();
        QCOMPARE(viewportPresenter.frameRateSampler()->framesPerSecondText(),
                 QStringLiteral("FPS: --"));
    }

    void realPageCapturesFixedSizeOverlayAndClearsSelectionOnDeactivate()
    {
        if (QGuiApplication::platformName() == QStringLiteral("offscreen")) {
            QSKIP("The fixed-size VTK page capture requires a real Windows OpenGL surface.");
        }
        const QDir legacyRoot(qEnvironmentVariable("NEWVISI_LEGACY_ROOT"));
        const QString stlPath = legacyRoot.filePath(
            QStringLiteral("resources/stl/减速机支座B(2).STL"));
        if (!QFileInfo::exists(stlPath)) {
            QSKIP("Set NEWVISI_LEGACY_ROOT to capture the real Task14b preview page.");
        }

        TaskExecutor executor;
        AppLogService log;
        AppStatusModel status(log);
        WorkpiecePreviewPage page(executor, status, log);
        auto *previewUser = page.findChild<QLabel *>(
            QStringLiteral("previewUserLabel"));
        auto *previewTime = page.findChild<QLabel *>(
            QStringLiteral("previewTimeLabel"));
        QVERIFY(previewUser);
        QVERIFY(previewTime);
        page.ensurePolished();
        previewUser->ensurePolished();
        previewTime->ensurePolished();
        QCOMPARE(previewUser->palette().color(QPalette::WindowText),
                 QColor(Qt::white));
        QCOMPARE(previewTime->palette().color(QPalette::WindowText),
                 QColor(Qt::white));
        page.resize(1440, 900);
        page.show();
        QVERIFY(page.onPageActivated());
        QSignalSpy completed(&page.controller(),
                             &WorkpiecePreviewController::loadCompleted);
        QVERIFY(page.presentWorkpiece(stlPath));
        QTRY_COMPARE_WITH_TIMEOUT(completed.count(), 1, 10000);
        QVERIFY(completed.last().at(0).value<OperationResult>());
        page.viewport().setTrackballVisible(true);
        page.viewport().setPresetView(GeometryViewDirection::NegativeZ);
        const quint64 beforeFrame = page.viewport().renderedFrameCount();
        page.viewport().requestRender();
        QTRY_VERIFY_WITH_TIMEOUT(page.viewport().renderedFrameCount() > beforeFrame,
                                 5000);
        QCoreApplication::processEvents();
        QVERIFY(QMetaObject::invokeMethod(
                                         page.viewportPresenter().frameRateSampler(),
                                         "sampleFramesPerSecond",
                                         Qt::DirectConnection));
        QVERIFY(page.viewportPresenter().frameRateSampler()->framesPerSecond() > 0);

        QCOMPARE(page.size(), QSize(1440, 900));
        QVERIFY(page.viewportPresenter().overlay()->isVisible());
        QCOMPARE(page.viewport().sceneDiagnostics().trackballActorCount, 4);
        const QString capturePath = qEnvironmentVariable("NEWVISI_VTK_CAPTURE_DIR");
        if (!capturePath.isEmpty()) {
            QDir().mkpath(capturePath);
            const QPixmap capture = page.grab();
            QVERIFY(!capture.isNull());
            QCOMPARE(capture.size(), QSize(1440, 900));
            QVERIFY(capture.save(QDir(capturePath).filePath(
                QStringLiteral("task14b-page-1440x900.png"))));

            page.viewport().setWireframeMode(true);
            const quint64 wireframeStart = page.viewport().renderedFrameCount();
            page.viewport().requestRender();
            QTRY_VERIFY_WITH_TIMEOUT(
                page.viewport().renderedFrameCount() > wireframeStart, 5000);
            QCoreApplication::processEvents();
            QVERIFY(page.grab().save(QDir(capturePath).filePath(
                QStringLiteral("task14b-sparse-wireframe-1440x900.png"))));
            page.viewport().setWireframeMode(false);
        }

        QVERIFY(page.viewport().setMesh(closedCubeMesh()));
        page.viewport().setPresetView(GeometryViewDirection::PositiveZ);
        QTRY_VERIFY_WITH_TIMEOUT(page.viewport().renderedFrameCount() > beforeFrame + 1,
                                 5000);
        QTest::mouseClick(&page.viewport(), Qt::LeftButton, Qt::NoModifier,
                          page.viewport().rect().center());
        QCOMPARE(page.viewport().selectedFaceCount(), 2);
        page.onPageDeactivated();
        QCOMPARE(page.viewport().selectedFaceCount(), 0);
        QCOMPARE(page.viewportPresenter().frameRateSampler()->framesPerSecondText(),
                 QStringLiteral("FPS: --"));
    }

    void vtkDepthBufferOccludesInternalWeld()
    {
        if (QGuiApplication::platformName() == QStringLiteral("offscreen")) {
            QSKIP("The pixel-level VTK depth test requires a real Windows OpenGL surface.");
        }

        GeometryViewport viewport;
        viewport.resize(640, 480);
        viewport.show();
        QTRY_VERIFY_WITH_TIMEOUT(viewport.contextGeneration() > 0, 5000);
        QVERIFY(viewport.context());
        QVERIFY(viewport.context()->isValid());
        QCOMPARE(viewport.context()->format().profile(),
                 QSurfaceFormat::CoreProfile);
        QVERIFY(viewport.context()->format().depthBufferSize() >= 24);
        QVERIFY(viewport.usesVtkRenderWindow());

        const OperationResult meshResult = viewport.setMesh(closedCubeMesh());
        QVERIFY2(meshResult.ok, qPrintable(meshResult.message));
        WeldSeam internal;
        internal.id = QStringLiteral("internal");
        internal.points = {QVector3D(-0.7F, 0.0F, 0.0F),
                           QVector3D(0.7F, 0.0F, 0.0F)};
        viewport.setWelds({internal});
        const OperationResult weldResult = viewport.showAllWelds();
        QVERIFY2(weldResult.ok, qPrintable(weldResult.message));
        QCOMPARE(viewport.sceneDiagnostics().geometryActorCount, 1);
        QCOMPARE(viewport.sceneDiagnostics().weldActorCount, 1);

        const quint64 initialFrames = viewport.renderedFrameCount();
        viewport.requestRender();
        QTRY_VERIFY_WITH_TIMEOUT(viewport.renderedFrameCount() > initialFrames, 5000);
        QCoreApplication::processEvents();
        const QImage frame = viewport.grabFramebuffer();
        QVERIFY(!frame.isNull());

        int objectPixels = 0;
        int yellowPixels = 0;
        for (int y = 0; y < frame.height(); ++y) {
            const QRgb *line = reinterpret_cast<const QRgb *>(frame.constScanLine(y));
            for (int x = 0; x < frame.width(); ++x) {
                const QColor pixel(line[x]);
                if (pixel.red() > 35 || pixel.green() > 35 || pixel.blue() > 35) {
                    ++objectPixels;
                }
                if (pixel.red() > 180 && pixel.green() > 150 && pixel.blue() < 100) {
                    ++yellowPixels;
                }
            }
        }
        QVERIFY2(objectPixels > 1000, "VTK did not produce a visible geometry frame.");
        QVERIFY2(yellowPixels < 5,
                 qPrintable(QStringLiteral("Internal weld leaked through the closed mesh: %1 yellow pixels")
                                .arg(yellowPixels)));
    }

    void realStlRendersThroughSeveralCameraAngles()
    {
        if (QGuiApplication::platformName() == QStringLiteral("offscreen")) {
            QSKIP("The real-model camera sweep requires a real Windows OpenGL surface.");
        }
        const QDir legacyRoot(qEnvironmentVariable("NEWVISI_LEGACY_ROOT"));
        const QString stlPath = legacyRoot.filePath(
            QStringLiteral("resources/stl/减速机支座B(2).STL"));
        if (!QFileInfo::exists(stlPath)) {
            QSKIP("Set NEWVISI_LEGACY_ROOT to run the real STL VTK camera sweep.");
        }

        GeometryService geometry;
        MeshData mesh;
        const OperationResult loaded = geometry.loadStl(stlPath, mesh);
        QVERIFY2(loaded.ok, qPrintable(loaded.message));

        GeometryViewport viewport;
        viewport.resize(960, 640);
        viewport.show();
        QTRY_VERIFY_WITH_TIMEOUT(viewport.contextGeneration() > 0, 5000);
        const OperationResult displayed = viewport.setMesh(std::move(mesh));
        QVERIFY2(displayed.ok, qPrintable(displayed.message));
        QTRY_VERIFY_WITH_TIMEOUT(viewport.renderedFrameCount() > 0, 5000);

        const QString capturePath = qEnvironmentVariable("NEWVISI_VTK_CAPTURE_DIR");
        if (!capturePath.isEmpty()) QDir().mkpath(capturePath);
        const QVector<QPoint> drags = {
            QPoint(170, 20), QPoint(-80, 125),
            QPoint(-190, -35), QPoint(95, -120)
        };
        const QPoint center = viewport.rect().center();
        const quintptr renderWindow = viewport.renderWindowIdentity();
        const quint64 contextGeneration = viewport.contextGeneration();
        double previousAzimuth = viewport.azimuthDegrees();
        double previousElevation = viewport.elevationDegrees();
        for (int angle = 0; angle < drags.size(); ++angle) {
            const quint64 previousFrames = viewport.renderedFrameCount();
            QTest::mousePress(&viewport, Qt::LeftButton, Qt::NoModifier, center);
            QTest::mouseMove(&viewport, center + drags.at(angle), 10);
            QTest::mouseRelease(&viewport, Qt::LeftButton, Qt::NoModifier,
                                center + drags.at(angle));
            QTRY_VERIFY_WITH_TIMEOUT(viewport.renderedFrameCount() > previousFrames, 5000);
            QVERIFY(viewport.azimuthDegrees() != previousAzimuth
                    || viewport.elevationDegrees() != previousElevation);
            previousAzimuth = viewport.azimuthDegrees();
            previousElevation = viewport.elevationDegrees();
            QCOMPARE(viewport.renderWindowIdentity(), renderWindow);
            QCOMPARE(viewport.contextGeneration(), contextGeneration);

            const QImage frame = viewport.grabFramebuffer();
            QVERIFY(!frame.isNull());
            if (!capturePath.isEmpty()) {
                QVERIFY(frame.save(QDir(capturePath).filePath(
                    QStringLiteral("real-stl-angle-%1.png").arg(angle + 1))));
            }
        }
    }
};

int runWorkpiecePreviewTests(int argc, char **argv)
{
    WorkpiecePreviewTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestWorkpiecePreview.moc"
