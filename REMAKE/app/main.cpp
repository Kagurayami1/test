#include "app/AppContext.h"
#include "models/PageId.h"
#include "rendering/SimulationViewport.h"
#include "pages/workpiece_preview/rendering/GeometryViewport.h"
#include "rendering/OpenGlSurfaceFormat.h"
#include "shell/MainWindow.h"

#include <QApplication>
#include <QCommandLineParser>
#include <QDir>
#include <QFileInfo>
#include <QPainter>
#include <QSurfaceFormat>
#include <QTimer>

using namespace newvisi;

int main(int argc, char *argv[])
{
    QCoreApplication::setAttribute(Qt::AA_UseDesktopOpenGL);
    QCoreApplication::setAttribute(Qt::AA_ShareOpenGLContexts);
    QSurfaceFormat::setDefaultFormat(OpenGlSurfaceFormat::applicationDefault());
    QApplication app(argc, argv);
    QCoreApplication::setOrganizationName(QStringLiteral("QHY"));
    QCoreApplication::setApplicationName(QStringLiteral("newVisi"));

    QCommandLineParser parser;
    parser.setApplicationDescription(QStringLiteral("邦普工业自动化焊接执行软件"));
    parser.addHelpOption();
    parser.addOption({QStringLiteral("smoke-exit-ms"), QStringLiteral("指定毫秒后退出，用于启动冒烟测试"),
                      QStringLiteral("milliseconds")});
    parser.addOption({QStringLiteral("screenshot-dir"), QStringLiteral("将固定尺寸窗口截图写入指定目录"),
                      QStringLiteral("directory")});
    parser.addOption({QStringLiteral("screenshot-delay-ms"),
                      QStringLiteral("截图前等待毫秒数，用于渲染验收"),
                      QStringLiteral("milliseconds"), QStringLiteral("1000")});
    parser.addOption({QStringLiteral("page"), QStringLiteral("启动或截图页面键"),
                      QStringLiteral("page-key"), QStringLiteral("task-exec")});
    parser.addOption({QStringLiteral("preview-path"),
                      QStringLiteral("直接打开指定 STL/PCD 的持久大预览，用于验收"),
                      QStringLiteral("path")});
    parser.process(app);

    const QDir appDir(QCoreApplication::applicationDirPath());
    QDir resourceRoot(appDir.filePath(QStringLiteral("resources")));
    if (!resourceRoot.exists()) resourceRoot = QDir(QStringLiteral(":/resources"));
    AppContext context(resourceRoot);
    MainWindow window(context);
    const QString pageKey = parser.value(QStringLiteral("page"));
    if (parser.isSet(QStringLiteral("screenshot-dir"))) {
        window.resize(1440, 900);
    }
    const OperationResult initialPage = window.showPageKey(pageKey);
    if (!initialPage) {
        return 2;
    }
    if (parser.isSet(QStringLiteral("preview-path"))) {
        const OperationResult preview = window.openWorkpiecePreview(
            parser.value(QStringLiteral("preview-path")));
        if (!preview) return 2;
    }
    window.show();

    if (parser.isSet(QStringLiteral("screenshot-dir"))) {
        const QString outputDirectory = QFileInfo(parser.value(QStringLiteral("screenshot-dir"))).absoluteFilePath();
        QDir().mkpath(outputDirectory);
        bool delayValid = false;
        const int requestedDelay = parser.value(QStringLiteral("screenshot-delay-ms"))
                                       .toInt(&delayValid);
        const int screenshotDelay = delayValid ? qMax(0, requestedDelay) : 1000;
        QTimer::singleShot(screenshotDelay, &app, [&app, &window, outputDirectory, pageKey] {
            const QString safeKey = pageKey.isEmpty() ? QStringLiteral("task-exec") : pageKey;
            QImage windowFrame = window.grab().toImage();
            bool viewportSaved = true;
            if (window.isWorkpiecePreviewVisible()) {
                if (auto *viewport = window.findChild<GeometryViewport *>()) {
                    const QImage frame = viewport->grabFramebuffer();
                    viewportSaved = !frame.isNull()
                                    && frame.save(QDir(outputDirectory).filePath(
                                        safeKey + QStringLiteral("-viewport.png")));
                    if (!frame.isNull()) {
                        QPainter painter(&windowFrame);
                        const QImage viewportWithOverlays = viewport->grab().toImage();
                        painter.drawImage(
                            QRect(viewport->mapTo(&window, QPoint(0, 0)), viewport->size()),
                            viewportWithOverlays.isNull() ? frame : viewportWithOverlays);
                    }
                }
            } else if (auto *viewport = window.findChild<SimulationViewport *>()) {
                const QImage frame = viewport->grabFramebuffer();
                viewportSaved = !frame.isNull()
                                && frame.save(QDir(outputDirectory).filePath(
                                    safeKey + QStringLiteral("-viewport.png")));
            }
            const bool saved = windowFrame.save(
                QDir(outputDirectory).filePath(safeKey + QStringLiteral(".png")));
            app.exit(saved && viewportSaved ? 0 : 2);
        });
    } else if (parser.isSet(QStringLiteral("smoke-exit-ms"))) {
        bool valid = false;
        const int delay = parser.value(QStringLiteral("smoke-exit-ms")).toInt(&valid);
        QTimer::singleShot(valid ? qMax(0, delay) : 1000, &app, &QCoreApplication::quit);
    }

    return app.exec();
}
