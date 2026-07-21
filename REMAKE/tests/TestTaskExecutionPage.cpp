#include "pages/task_execution/TaskExecutionPage.h"
#include "pages/task_execution/WeldTaskSidebar.h"
#include "pages/task_execution/monitor/BottomMonitorPanel.h"
#include "pages/task_execution/overlays/SimulationOverlays.h"
#include "pages/task_execution/controls/RightControlSidebar.h"

#include <QAbstractButton>
#include <QAbstractItemView>
#include <QFrame>
#include <QLayout>
#include <QScrollArea>
#include <QScrollBar>
#include <QTest>

using namespace newvisi;

class TaskExecutionPageTests : public QObject
{
    Q_OBJECT

private slots:
    void baselineGeometryMatchesLegacyThreeColumnContract()
    {
        TaskExecutionPage page;
        page.resize(1440, 785);
        page.show();
        QCoreApplication::processEvents();

        auto *left = page.findChild<QFrame *>(QStringLiteral("weldTaskSidebar"));
        auto *center = page.findChild<QWidget *>(QStringLiteral("centerWorkspace"));
        auto *viewport = page.findChild<QFrame *>(QStringLiteral("simulationViewportHost"));
        auto *bottom = page.findChild<QFrame *>(QStringLiteral("bottomMonitorPanel"));
        auto *right = page.findChild<QFrame *>(QStringLiteral("rightControlSidebar"));
        QVERIFY(left);
        QVERIFY(center);
        QVERIFY(viewport);
        QVERIFY(bottom);
        QVERIFY(right);

        QCOMPARE(page.layout()->count(), 3);
        QCOMPARE(page.layout()->contentsMargins(), QMargins(0, 0, 0, 0));
        QCOMPARE(page.layout()->spacing(), 0);
        QCOMPARE(left->parentWidget(), &page);
        QCOMPARE(center->parentWidget(), &page);
        QCOMPARE(right->parentWidget(), &page);
        QCOMPARE(viewport->parentWidget(), center);
        QCOMPARE(bottom->parentWidget(), center);

        QCOMPARE(left->geometry(), QRect(0, 0, 320, 785));
        QCOMPARE(center->geometry(), QRect(320, 0, 800, 785));
        QCOMPARE(right->geometry(), QRect(1120, 0, 320, 785));
        QCOMPARE(viewport->geometry(), QRect(0, 0, 800, 585));
        QCOMPARE(bottom->geometry(), QRect(0, 585, 800, 200));
    }

    void minimumGeometryKeepsEveryRegionVisibleAndDisjoint()
    {
        TaskExecutionPage page;
        page.resize(1, 1);
        page.show();
        QCoreApplication::processEvents();

        auto *left = page.findChild<QFrame *>(QStringLiteral("weldTaskSidebar"));
        auto *center = page.findChild<QWidget *>(QStringLiteral("centerWorkspace"));
        auto *viewport = page.findChild<QFrame *>(QStringLiteral("simulationViewportHost"));
        auto *bottom = page.findChild<QFrame *>(QStringLiteral("bottomMonitorPanel"));
        auto *right = page.findChild<QFrame *>(QStringLiteral("rightControlSidebar"));
        QVERIFY(left);
        QVERIFY(center);
        QVERIFY(viewport);
        QVERIFY(bottom);
        QVERIFY(right);

        QCOMPARE(page.size(), QSize(960, 320));
        QCOMPARE(left->width(), 320);
        QCOMPARE(center->width(), 320);
        QCOMPARE(right->width(), 320);
        QCOMPARE(viewport->height(), 120);
        QCOMPARE(bottom->height(), 200);
        QCOMPARE(left->geometry().right() + 1, center->geometry().left());
        QCOMPARE(center->geometry().right() + 1, right->geometry().left());
        QCOMPARE(viewport->geometry().bottom() + 1, bottom->geometry().top());
    }

    void scrollingAndCollapsedContentCannotResizeSidebars()
    {
        TaskExecutionPage page;
        page.resize(1440, 785);
        page.show();

        auto *left = page.findChild<QFrame *>(QStringLiteral("weldTaskSidebar"));
        auto *right = page.findChild<QFrame *>(QStringLiteral("rightControlSidebar"));
        QVERIFY(left);
        QVERIFY(right);
        QVERIFY(left->layout());
        QVERIFY(right->layout());

        auto *scrollArea = new QScrollArea;
        auto *wideContent = new QWidget;
        wideContent->setMinimumSize(800, 1200);
        scrollArea->setWidget(wideContent);
        right->layout()->addWidget(scrollArea);

        auto *collapsibleContent = new QWidget;
        collapsibleContent->setMinimumHeight(400);
        left->layout()->addWidget(collapsibleContent);
        QCoreApplication::processEvents();
        QCOMPARE(left->width(), 320);
        QCOMPARE(right->width(), 320);

        scrollArea->verticalScrollBar()->setValue(scrollArea->verticalScrollBar()->maximum());
        collapsibleContent->hide();
        QCoreApplication::processEvents();
        QCOMPARE(left->width(), 320);
        QCOMPARE(right->width(), 320);
    }

    void lifecycleInstallsDeliveredTaskPageChildInterfaces()
    {
        TaskExecutionPage page;
        QVERIFY(!page.isPageActive());
        QVERIFY(page.onPageActivated());
        QVERIFY(page.isPageActive());
        auto *sidebar = page.findChild<WeldTaskSidebar *>();
        auto *viewport = page.findChild<QFrame *>(QStringLiteral("simulationViewportHost"));
        auto *bottom = page.findChild<QFrame *>(QStringLiteral("bottomMonitorPanel"));
        auto *right = page.findChild<QFrame *>(QStringLiteral("rightControlSidebar"));
        QVERIFY(sidebar);
        QVERIFY(page.findChild<PlaybackOverlay *>());
        QVERIFY(page.findChild<SystemStatusOverlay *>());
        QVERIFY(page.findChild<ViewAxisOverlay *>());
        QVERIFY(page.findChild<TcpTelemetryOverlay *>());
        auto *monitor = bottom->findChild<BottomMonitorPanel *>();
        QVERIFY(viewport);
        QVERIFY(bottom);
        QVERIFY(right);
        QVERIFY(monitor);
        QCOMPARE(&page.bottomMonitor(), monitor);
        QCOMPARE(&page.taskSidebar(), sidebar);
        QVERIFY(!sidebar->findChildren<QAbstractItemView *>().isEmpty());
        QVERIFY(viewport->findChildren<QAbstractItemView *>().isEmpty());
        QCOMPARE(bottom->findChildren<QAbstractButton *>().size(), 3);
        QCOMPARE(bottom->findChildren<QAbstractItemView *>().size(), 5);
        QVERIFY(monitor->isRefreshActive());
        auto *controls = right->findChild<RightControlSidebar *>();
        QVERIFY(controls);
        QCOMPARE(&page.rightControlSidebar(), controls);
        QVERIFY(!right->findChildren<QAbstractButton *>().isEmpty());
        QVERIFY(!right->findChildren<QAbstractItemView *>().isEmpty());
        page.onPageDeactivated();
        QVERIFY(!page.isPageActive());
        QVERIFY(!monitor->isRefreshActive());
    }
};

int runTaskExecutionPageTests(int argc, char **argv)
{
    TaskExecutionPageTests tests;
    return QTest::qExec(&tests, argc, argv);
}

#include "TestTaskExecutionPage.moc"
