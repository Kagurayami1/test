#include "app/AppContext.h"
#include "dialogs/AIAssistDialog.h"
#include "models/AppStatusModel.h"
#include "pages/ai_assist/AIAssistPage.h"
#include "pages/global_params/GlobalParamsPage.h"
#include "pages/workpiece_preview/WorkpiecePreviewPage.h"
#include "pages/workpiece_preview/rendering/GeometryViewport.h"
#include "services/AppLogService.h"
#include "shell/GlobalParamsMenu.h"
#include "shell/AIAssistButton.h"
#include "shell/IPageLifecycle.h"
#include "shell/MainToolBar.h"
#include "shell/MainWindow.h"
#include "shell/PageRegistry.h"
#include "shell/StatusBar.h"
#include "shell/TitleBar.h"

#include <QAbstractButton>
#include <QColor>
#include <QDate>
#include <QDialog>
#include <QEnterEvent>
#include <QLabel>
#include <QRegularExpression>
#include <QSignalSpy>
#include <QStackedWidget>
#include <QTemporaryDir>
#include <QTest>
#include <QTime>
#include <QToolButton>

using namespace newvisi;

namespace {

class PreviewLifecyclePage : public QWidget, public IPageLifecycle
{
public:
    explicit PreviewLifecyclePage(QStringList &events, QWidget *parent = nullptr)
        : QWidget(parent), m_events(events)
    {
        setObjectName(QStringLiteral("testPersistentPreview"));
    }

    OperationResult onPageActivated() override
    {
        m_events.append(QStringLiteral("preview:activate"));
        return OperationResult::success();
    }

    void onPageDeactivated() override
    {
        m_events.append(QStringLiteral("preview:deactivate"));
    }

private:
    QStringList &m_events;
};

} // namespace

class ShellTests : public QObject
{
    Q_OBJECT

private slots:
    void mainWindowMatchesChromeBaseline()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);

        QCOMPARE(window.size(), QSize(1280, 720));
        QCOMPARE(window.minimumSize(), QSize(1180, 720));
        QVERIFY(window.windowFlags().testFlag(Qt::FramelessWindowHint));

        auto *titleBar = window.findChild<TitleBar *>(QStringLiteral("titleBarFrame"));
        auto *clock = window.findChild<QLabel *>(QStringLiteral("currentTimeLabel"));
        auto *user = window.findChild<QLabel *>(QStringLiteral("userLabel"));
        auto *logo = window.findChild<QLabel *>(QStringLiteral("appLogoLabel"));
        auto *appName = window.findChild<QLabel *>(QStringLiteral("appNameLabel"));
        auto *minimize = window.findChild<QToolButton *>(QStringLiteral("windowMinimizeButton"));
        auto *maximize = window.findChild<QToolButton *>(QStringLiteral("windowMaximizeButton"));
        QVERIFY(titleBar);
        QVERIFY(clock);
        QVERIFY(user);
        QVERIFY(logo);
        QVERIFY(appName);
        QVERIFY(minimize);
        QVERIFY(maximize);
        const qint64 normalMaximizeIcon = maximize->icon().cacheKey();
        QCOMPARE(maximize->toolTip(), QStringLiteral("最大化"));
        QCOMPARE(titleBar->height(), 30);
        QCOMPARE(logo->size(), QSize(160, 18));
        QVERIFY(!logo->pixmap(Qt::ReturnByValue).isNull());
        QVERIFY(QRegularExpression(QStringLiteral("^\\d{4}-\\d{2}-\\d{2} "))
                    .match(clock->text()).hasMatch());

        window.show();
        QCoreApplication::processEvents();
        QCOMPARE(user->palette().color(QPalette::WindowText), QColor(Qt::white));
        QCOMPARE(clock->palette().color(QPalette::WindowText), QColor(Qt::white));
        QCOMPARE(logo->mapTo(titleBar, QPoint(0, 0)).x(), 10);
        QVERIFY(qAbs(appName->mapTo(titleBar, appName->rect().center()).x()
                     - titleBar->rect().center().x()) <= 1);
        QSignalSpy dragSpy(titleBar, &TitleBar::dragRequested);
        QTest::mouseClick(titleBar, Qt::LeftButton, Qt::NoModifier,
                          QPoint(titleBar->width() / 2, titleBar->height() / 2));
        QCOMPARE(dragSpy.count(), 1);
        QTest::mouseDClick(titleBar, Qt::LeftButton, Qt::NoModifier,
                           QPoint(titleBar->width() / 2, titleBar->height() / 2));
        QTRY_VERIFY_WITH_TIMEOUT(window.isMaximized(), 1000);
        QTRY_COMPARE(maximize->toolTip(), QStringLiteral("还原"));
        QVERIFY(maximize->icon().cacheKey() != normalMaximizeIcon);
        auto *previewMaximize = window.workpiecePreviewPage()->findChild<QToolButton *>(
            QStringLiteral("previewMaximizeButton"));
        QVERIFY(previewMaximize);
        QCOMPARE(previewMaximize->toolTip(), QStringLiteral("还原"));
        maximize->click();
        QTRY_VERIFY_WITH_TIMEOUT(!window.isMaximized(), 1000);
        QTRY_COMPARE(maximize->toolTip(), QStringLiteral("最大化"));
        QCOMPARE(previewMaximize->toolTip(), QStringLiteral("最大化"));
        minimize->click();
        QTRY_VERIFY_WITH_TIMEOUT(window.isMinimized(), 1000);
        window.showNormal();
    }

    void rootStackKeepsOnePersistentPreviewPage()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);
        auto *preview = window.workpiecePreviewPage();
        QVERIFY(preview);
        auto *replacement = new QWidget;
        QVERIFY(!window.setPersistentWorkpiecePreviewPage(replacement));
        delete replacement;
        auto *rootStack = window.findChild<QStackedWidget *>(QStringLiteral("rootPageStack"));
        auto *shell = window.findChild<QWidget *>(QStringLiteral("mainShellPage"));
        auto *previewHost = window.findChild<QWidget *>(QStringLiteral("workpiecePreviewPageHost"));
        QVERIFY(rootStack);
        QCOMPARE(rootStack->count(), 2);
        QCOMPARE(rootStack->currentWidget(), shell);
        QCOMPARE(window.pageRegistry().constructedPageCount(), 1);

        QVERIFY(window.showWorkpiecePreview());
        QVERIFY(window.isWorkpiecePreviewVisible());
        QCOMPARE(rootStack->currentWidget(), previewHost);
        QCOMPARE(preview->activationCount(), 1);
        QCOMPARE(window.pageRegistry().constructedPageCount(), 1);

        QVERIFY(window.showMainShell());
        QVERIFY(!window.isWorkpiecePreviewVisible());
        QCOMPARE(rootStack->currentWidget(), shell);
        QCOMPARE(preview->deactivationCount(), 1);
        QCOMPARE(window.pageRegistry().constructedPageCount(), 1);
        QCOMPARE(preview->parentWidget(), previewHost);
        QCOMPARE(preview->viewport().parentWidget(), preview);
    }

    void aiAssistMatchesLegacyAnimationAndOpensNonModalDialog()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);
        window.show();

        const QString capturePath = qEnvironmentVariable("NEWVISI_AI_CAPTURE_DIR");
        const auto captureWindow = [&window, &capturePath](const QString &fileName) {
            if (capturePath.isEmpty()) return true;
            return QDir().mkpath(capturePath)
                   && window.grab().save(QDir(capturePath).filePath(fileName));
        };

        auto *button = window.findChild<AIAssistButton *>(QStringLiteral("aiAssistButton"));
        auto *titleBar = window.findChild<TitleBar *>(QStringLiteral("titleBarFrame"));
        auto *userLabel = window.findChild<QLabel *>(QStringLiteral("userLabel"));
        auto *clockLabel = window.findChild<QLabel *>(QStringLiteral("currentTimeLabel"));
        QVERIFY(button);
        QVERIFY(titleBar);
        QVERIFY(userLabel);
        QVERIFY(clockLabel);
        QCOMPARE(titleBar->width(), window.width());
        QCOMPARE(button->text(), QStringLiteral("AI辅助"));
        QCOMPARE(button->size(), QSize(32, 32));
        QCOMPARE(button->backgroundColor(), QColor(Qt::transparent));
        QCOMPARE(button->iconPrimaryColor(), QColor(QStringLiteral("#FFFFFF")));
        QCOMPARE(button->iconSecondaryColor(), QColor(QStringLiteral("#CFD8DC")));
        QVERIFY(captureWindow(QStringLiteral("ai-assist-collapsed.png")));

        const QPointF center(button->rect().center());
        QEnterEvent enter(center, center, center);
        QCoreApplication::sendEvent(button, &enter);
        QTRY_COMPARE_WITH_TIMEOUT(button->width(), 85, 1000);
        QTRY_COMPARE_WITH_TIMEOUT(button->backgroundColor(),
                                  QColor(QStringLiteral("#333333")), 1000);
        QTRY_COMPARE_WITH_TIMEOUT(button->iconPrimaryColor(),
                                  QColor(QStringLiteral("#29B6F6")), 1000);
        QTRY_COMPARE_WITH_TIMEOUT(button->iconSecondaryColor(),
                                  QColor(QStringLiteral("#0277BD")), 1000);
        QTRY_VERIFY_WITH_TIMEOUT(qAbs(button->iconRotation() + 360.0) < 0.01, 1000);
        QTRY_VERIFY_WITH_TIMEOUT(qAbs(button->textOpacity() - 1.0) < 0.01, 1000);
        QTRY_VERIFY_WITH_TIMEOUT(qAbs(button->textOffset()) < 0.01, 1000);
        QCOMPARE(titleBar->width(), window.width());
        QVERIFY(userLabel->mapTo(titleBar, QPoint()).x() > titleBar->width() / 2);
        QVERIFY(clockLabel->mapTo(titleBar, QPoint()).x() > titleBar->width() / 2);
        QVERIFY(captureWindow(QStringLiteral("ai-assist-expanded.png")));

        QTest::mousePress(button, Qt::LeftButton);
        QTRY_COMPARE_WITH_TIMEOUT(button->backgroundColor(),
                                  QColor(QStringLiteral("#444444")), 1000);
        QTRY_VERIFY_WITH_TIMEOUT(qAbs(button->pressScale() - 0.95) < 0.01, 500);
        QTest::mouseRelease(button, Qt::LeftButton);
        QTRY_VERIFY_WITH_TIMEOUT(qAbs(button->pressScale() - 1.0) < 0.01, 500);

        QEvent leave(QEvent::Leave);
        QCoreApplication::sendEvent(button, &leave);
        QTRY_COMPARE_WITH_TIMEOUT(button->width(), 32, 1000);
        QTRY_COMPARE_WITH_TIMEOUT(button->backgroundColor(), QColor(Qt::transparent), 1000);
        QTRY_VERIFY_WITH_TIMEOUT(qAbs(button->textOpacity()) < 0.01, 1000);

        button->click();
        auto *dialog = window.findChild<AIAssistDialog *>(QStringLiteral("aiAssistDialog"));
        QTRY_VERIFY(dialog && dialog->isVisible());
        QVERIFY(!dialog->isModal());
        QCOMPARE(dialog->windowModality(), Qt::NonModal);
        auto *page = dialog->findChild<AIAssistPage *>(QStringLiteral("aiAssistPage"));
        QVERIFY(page);
        auto *taskHeader = page->findChild<QLabel *>(QStringLiteral("taskHeaderLabel"));
        auto *composerPlaceholder = page->findChild<QLabel *>(
            QStringLiteral("composerPlaceholderLabel"));
        auto *closeButton = page->findChild<QToolButton *>(QStringLiteral("closeButton"));
        QVERIFY(taskHeader);
        QVERIFY(composerPlaceholder);
        QVERIFY(closeButton);
        QVERIFY(!page->findChild<QFrame *>(QStringLiteral("taskListFrame")));
        QVERIFY(!page->findChild<QLabel *>(QStringLiteral("modelLabel")));
        QCOMPARE(taskHeader->text(), QStringLiteral("任务"));
        QCOMPARE(composerPlaceholder->text(), QStringLiteral("随心输入"));
        QCoreApplication::processEvents();
        QTest::qWait(50);
        if (!capturePath.isEmpty()) {
            QVERIFY(dialog->grab().save(
                QDir(capturePath).filePath(QStringLiteral("ai-assist-page.png"))));
        }
        closeButton->click();
        QTRY_VERIFY_WITH_TIMEOUT(!dialog->isVisible(), 1000);
    }

    void toolbarOrderKeysAndPopupMatchLegacyShell()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);
        window.show();

        auto *toolbar = window.findChild<MainToolBar *>(QStringLiteral("mainToolbarFrame"));
        auto *menu = window.findChild<GlobalParamsMenu *>(QStringLiteral("globalParamsOverlay"));
        QVERIFY(toolbar);
        QVERIFY(menu);
        QCOMPARE(toolbar->height(), 60);

        QStringList objectNames;
        QStringList texts;
        const auto actions = toolbar->findChildren<QToolButton *>(QString(), Qt::FindDirectChildrenOnly);
        for (QToolButton *action : actions) {
            objectNames.append(action->objectName());
            texts.append(action->text());
            QCOMPARE(action->size(), QSize(56, 50));
        }
        QCOMPARE(objectNames,
                 QStringList({QStringLiteral("fileAction"),
                              QStringLiteral("openAction"),
                              QStringLiteral("importWorkpieceAction"),
                              QStringLiteral("workpieceManagerAction"),
                              QStringLiteral("taskExecutionAction"),
                              QStringLiteral("returnHomeAction"),
                              QStringLiteral("deviceManagementAction"),
                              QStringLiteral("initialPositioningAction"),
                              QStringLiteral("seamTrackingAction"),
                              QStringLiteral("servoStatusAction"),
                              QStringLiteral("pointCloudReconstructionAction"),
                              QStringLiteral("endAutoMapAction"),
                              QStringLiteral("plcProcessAction"),
                              QStringLiteral("globalParamsAction"),
                              QStringLiteral("offsetCompensationAction"),
                              QStringLiteral("offlineProgrammingAction"),
                              QStringLiteral("helpAction"),
                              QStringLiteral("productionReportAction")}));
        QCOMPARE(texts,
                 QStringList({QStringLiteral("文件"), QStringLiteral("打开"),
                              QStringLiteral("导入工件"), QStringLiteral("工件管理"),
                              QStringLiteral("任务执行"), QStringLiteral("回原点"),
                              QStringLiteral("焊机"), QStringLiteral("初定位"),
                              QStringLiteral("寻缝器"), QStringLiteral("伺服状态"),
                              QStringLiteral("点云重建"), QStringLiteral("端部自动图"),
                              QStringLiteral("PLC过程"), QStringLiteral("全局参数⌄"),
                              QStringLiteral("偏移补偿"), QStringLiteral("离线编程"),
                              QStringLiteral("帮助"), QStringLiteral("生产报表")}));

        auto *workpiece = window.findChild<QToolButton *>(QStringLiteral("workpieceManagerAction"));
        auto *importWorkpiece = window.findChild<QToolButton *>(QStringLiteral("importWorkpieceAction"));
        auto *global = window.findChild<QToolButton *>(QStringLiteral("globalParamsAction"));
        auto *calibration = window.findChild<QToolButton *>(QStringLiteral("globalParamsCalibrationAction"));
        QVERIFY(workpiece);
        QVERIFY(importWorkpiece);
        QVERIFY(global);
        QVERIFY(calibration);

        workpiece->click();
        QCOMPARE(window.currentPageKey(), QStringLiteral("workpiece-mgr"));
        QVERIFY(workpiece->isChecked());
        workpiece->click();
        QCOMPARE(window.currentPageKey(), QStringLiteral("workpiece-mgr"));
        QVERIFY(workpiece->isChecked());
        importWorkpiece->click();
        QCOMPARE(window.currentPageKey(), QStringLiteral("workpiece-mgr"));

        global->click();
        QTRY_VERIFY(menu->isVisible());
        QVERIFY(!global->isChecked());
        QVERIFY(workpiece->isChecked());
        QVERIFY(menu->isWindow());
        QCOMPARE(menu->windowType(), Qt::Popup);
        const int anchorX = global->mapTo(toolbar, QPoint(0, 0)).x() - 8;
        QCOMPARE(menu->pos(), toolbar->mapToGlobal(QPoint(anchorX, toolbar->height() - 2)));

        calibration->click();
        QTRY_VERIFY(!menu->isVisible());
        QCOMPARE(window.currentPageKey(), QStringLiteral("global-params-calibration"));
        QVERIFY(global->isChecked());
        QVERIFY(calibration->isChecked());
        auto *paramsPage = qobject_cast<GlobalParamsPage *>(
            window.pageRegistry().instance(PageId::GlobalParams));
        QVERIFY(paramsPage);
        QCOMPARE(paramsPage->currentPageKey(), QStringLiteral("global-params-calibration"));
        auto *placeholderTitle = paramsPage->findChild<QLabel *>(QStringLiteral("placeholderPageTitleLabel"));
        auto *placeholderMessage = paramsPage->findChild<QLabel *>(QStringLiteral("placeholderPageMessageLabel"));
        QVERIFY(placeholderTitle);
        QVERIFY(placeholderMessage);
        QCOMPARE(placeholderTitle->text(), QStringLiteral("标定参数"));
        QVERIFY(placeholderMessage->text().contains(QStringLiteral("占位")));

        global->click();
        QTRY_VERIFY(menu->isVisible());
        QTest::keyClick(menu, Qt::Key_Escape);
        QTRY_VERIFY(!menu->isVisible());

        const QString previousKey = window.currentPageKey();
        QVERIFY(!window.showPageKey(QStringLiteral("global-params-unknown")));
        QCOMPARE(window.currentPageKey(), previousKey);
    }

    void statusModelKeepsTelemetrySourceExplicitAcrossDisconnectAndRecovery()
    {
        AppLogService log;
        AppStatusModel model(log);

        QCOMPARE(model.telemetryMode(), AppStatusModel::TelemetryMode::Unavailable);
        QVERIFY(model.currentStateText().contains(QStringLiteral("未接入")));
        QVERIFY(model.tcpText().contains(QStringLiteral("--")));
        QVERIFY(!model.tcpText().contains(QStringLiteral("0.000")));

        QSignalSpy clockSpy(&model, &AppStatusModel::clockChanged);
        model.updateClock(QDateTime(QDate(2026, 7, 15), QTime(9, 8, 7)));
        QCOMPARE(clockSpy.count(), 1);
        QCOMPARE(model.currentTimeText(), QStringLiteral("2026-07-15 09:08:07"));

        TelemetrySnapshot snapshot;
        snapshot.tcp = {1.25, -2.5, 3.75, 4.0, -5.0, 6.0};
        model.setDemoTelemetry(snapshot, 120.0, 23.4, QStringLiteral("仿真就绪"));
        QCOMPARE(model.telemetryMode(), AppStatusModel::TelemetryMode::Demo);
        QVERIFY(model.currentStateText().contains(QStringLiteral("演示")));
        QVERIFY(model.tcpText().contains(QStringLiteral("1.250")));
        QCOMPARE(model.statusTone(), QStringLiteral("warning"));

        model.beginLiveTelemetry();
        QCOMPARE(model.telemetryMode(), AppStatusModel::TelemetryMode::LiveNoData);
        QVERIFY(model.currentStateText().contains(QStringLiteral("实时")));
        QVERIFY(model.currentStateText().contains(QStringLiteral("暂无数据")));
        QVERIFY(model.tcpText().contains(QStringLiteral("--")));

        model.applyLiveTelemetry(snapshot, 121.0, 24.5, QStringLiteral("焊接中"));
        QCOMPARE(model.telemetryMode(), AppStatusModel::TelemetryMode::Live);
        QVERIFY(model.currentStateText().contains(QStringLiteral("实时")));
        QCOMPARE(model.statusTone(), QStringLiteral("ok"));

        model.setTelemetryDisconnected(QStringLiteral("连接超时"));
        QCOMPARE(model.telemetryMode(), AppStatusModel::TelemetryMode::Disconnected);
        QVERIFY(model.currentStateText().contains(QStringLiteral("断连")));
        QVERIFY(model.currentStateText().contains(QStringLiteral("连接超时")));
        QVERIFY(model.tcpText().contains(QStringLiteral("--")));
        QCOMPARE(model.statusTone(), QStringLiteral("error"));

        snapshot.tcp.x = 9.0;
        model.applyLiveTelemetry(snapshot, 90.0, 20.0, QStringLiteral("已恢复"));
        QCOMPARE(model.telemetryMode(), AppStatusModel::TelemetryMode::Live);
        QVERIFY(model.currentStateText().contains(QStringLiteral("已恢复")));
        QVERIFY(model.tcpText().contains(QStringLiteral("9.000")));

        log.append(LogLevel::Warning, QStringLiteral("焊机未接入"));
        QVERIFY(model.latestStatusText().contains(QStringLiteral("WARN")));
        QVERIFY(model.latestStatusText().contains(QStringLiteral("焊机未接入")));
    }

    void statusBarAndClockRenderOnlyModelState()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);

        auto *statusBar = window.findChild<StatusBar *>(QStringLiteral("statusBarFrame"));
        auto *clock = window.findChild<QLabel *>(QStringLiteral("currentTimeLabel"));
        auto *tcp = window.findChild<QLabel *>(QStringLiteral("tcpStatusLabel"));
        auto *state = window.findChild<QLabel *>(QStringLiteral("systemStatusLabel"));
        auto *version = window.findChild<QLabel *>(QStringLiteral("versionLabel"));
        QVERIFY(statusBar);
        QVERIFY(clock);
        QVERIFY(tcp);
        QVERIFY(state);
        QVERIFY(version);
        QCOMPARE(clock->text(), context.status().currentTimeText());
        QCOMPARE(tcp->text(), context.status().tcpText());
        QVERIFY(state->text().contains(QStringLiteral("未接入")));
        QCOMPARE(state->property("statusTone").toString(), QStringLiteral("warning"));
        QCOMPARE(version->text(), QStringLiteral("V1.0.0"));

        TelemetrySnapshot snapshot;
        snapshot.tcp = {10.0, 20.0, 30.0, 1.0, 2.0, 3.0};
        context.status().setDemoTelemetry(snapshot, 110.0, 22.5,
                                          QStringLiteral("仿真就绪"));
        QCOMPARE(tcp->text(), context.status().tcpText());
        QVERIFY(state->text().contains(QStringLiteral("演示")));

        context.status().setTelemetryDisconnected();
        QVERIFY(state->text().contains(QStringLiteral("断连")));
        QVERIFY(tcp->text().contains(QStringLiteral("--")));
        QCOMPARE(state->property("statusTone").toString(), QStringLiteral("error"));
    }

    void retiredUserDialogHasNoMainlineEntryOrResidualTopLevelObject()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);
        window.show();

        auto *userLabel = window.findChild<QLabel *>(QStringLiteral("userLabel"));
        QVERIFY(userLabel);
        QCOMPARE(userLabel->text(), QStringLiteral("当前用户: admin"));
        QVERIFY(qobject_cast<QAbstractButton *>(userLabel) == nullptr);

        const auto dialogCount = [] {
            int count = 0;
            for (QWidget *widget : QApplication::topLevelWidgets()) {
                if (qobject_cast<QDialog *>(widget)) {
                    ++count;
                }
            }
            return count;
        };
        const int before = dialogCount();
        for (int index = 0; index < 3; ++index) {
            QTest::mouseClick(userLabel, Qt::LeftButton);
        }
        QCoreApplication::processEvents();
        QCOMPARE(dialogCount(), before);
    }

    void closeDeactivatesPreviewBeforeAppContextShutdown()
    {
        QTemporaryDir resources;
        QTemporaryDir runtime;
        AppContext context(QDir(resources.path()), QDir(runtime.path()));
        MainWindow window(context);
        auto *preview = window.workpiecePreviewPage();
        QVERIFY(preview);
        QVERIFY(window.showWorkpiecePreview());
        bool shutdownWasOrdered = false;
        connect(&context.log(), &AppLogService::entryAdded, this,
                [preview, &shutdownWasOrdered](const QString &, const QString &,
                                               const QString &message, const QDateTime &) {
                    if (message == QStringLiteral("后台任务已停止")) {
                        shutdownWasOrdered = preview->isShutdown()
                            && preview->deactivationCount() == 1;
                    }
                });

        window.show();
        QVERIFY(window.close());
        QVERIFY(shutdownWasOrdered);
    }
};

int runShellTests(int argc, char **argv)
{
    ShellTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestShell.moc"
