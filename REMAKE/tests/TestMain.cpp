#include "rendering/OpenGlSurfaceFormat.h"

#include <QApplication>
#include <QCoreApplication>
#include <QSurfaceFormat>

int runFoundationTests(int argc, char **argv);
int runBottomMonitorTests(int argc, char **argv);
int runSharedCapabilityTests(int argc, char **argv);
int runShellTests(int argc, char **argv);
int runTaskExecutionPageTests(int argc, char **argv);
int runWeldTaskSidebarTests(int argc, char **argv);
int runSimulationViewportTests(int argc, char **argv);
int runSimulationOverlayTests(int argc, char **argv);
int runRightControlTests(int argc, char **argv);
int runWorkpieceManagerTests(int argc, char **argv);
int runWorkpiecePreviewTests(int argc, char **argv);
int runContinuousSurfaceSelectorTests(int argc, char **argv);

int main(int argc, char **argv)
{
    const QByteArray suite = qgetenv("NEWVISI_TEST_SUITE");
    if (suite == "continuous-surface-selector") {
        QCoreApplication app(argc, argv);
        return runContinuousSurfaceSelectorTests(argc, argv);
    }
    QCoreApplication::setAttribute(Qt::AA_UseDesktopOpenGL);
    QCoreApplication::setAttribute(Qt::AA_ShareOpenGLContexts);
    QSurfaceFormat::setDefaultFormat(
        newvisi::OpenGlSurfaceFormat::applicationDefault());
    QApplication app(argc, argv);
    if (suite == "bottom-monitor") return runBottomMonitorTests(argc, argv);
    if (suite == "foundation") return runFoundationTests(argc, argv);
    if (suite == "shared") return runSharedCapabilityTests(argc, argv);
    if (suite == "shell") return runShellTests(argc, argv);
    if (suite == "task-execution") return runTaskExecutionPageTests(argc, argv);
    if (suite == "task-sidebar") return runWeldTaskSidebarTests(argc, argv);
    if (suite == "simulation-viewport") return runSimulationViewportTests(argc, argv);
    if (suite == "simulation-overlays") return runSimulationOverlayTests(argc, argv);
    if (suite == "right-controls") return runRightControlTests(argc, argv);
    if (suite == "workpiece-manager") return runWorkpieceManagerTests(argc, argv);
    if (suite == "workpiece-preview") return runWorkpiecePreviewTests(argc, argv);
    int status = runBottomMonitorTests(argc, argv);
    status |= runContinuousSurfaceSelectorTests(argc, argv);
    status |= runFoundationTests(argc, argv);
    status |= runSharedCapabilityTests(argc, argv);
    status |= runShellTests(argc, argv);
    status |= runTaskExecutionPageTests(argc, argv);
    status |= runWeldTaskSidebarTests(argc, argv);
    status |= runSimulationViewportTests(argc, argv);
    status |= runSimulationOverlayTests(argc, argv);
    status |= runRightControlTests(argc, argv);
    status |= runWorkpieceManagerTests(argc, argv);
    status |= runWorkpiecePreviewTests(argc, argv);
    return status;
}
