#include "pages/task_execution/monitor/BottomMonitorPanel.h"

#include "pages/task_execution/monitor/AlarmModel.h"
#include "pages/task_execution/monitor/IoStateModel.h"
#include "pages/task_execution/monitor/LogModel.h"
#include "services/AppLogService.h"
#include "services/RuntimeEventStore.h"
#include "ui_BottomMonitorPanel.h"

#include <QAbstractItemModel>
#include <QButtonGroup>
#include <QEvent>
#include <QFont>
#include <QFontMetrics>
#include <QListView>
#include <QPainter>
#include <QPushButton>
#include <QSortFilterProxyModel>
#include <QStyleOptionViewItem>
#include <QStyledItemDelegate>
#include <QTimer>

namespace newvisi {
namespace {

class TextLineDelegate final : public QStyledItemDelegate
{
public:
    using QStyledItemDelegate::QStyledItemDelegate;

    void paint(QPainter *painter,
               const QStyleOptionViewItem &option,
               const QModelIndex &index) const override
    {
        painter->save();
        QFont font(QStringLiteral("Consolas"));
        font.setPixelSize(12);
        painter->setFont(font);
        painter->setPen(index.data(Qt::ForegroundRole).value<QColor>());
        const QRect textRect = option.rect.adjusted(1, 0, -1, 0);
        const QString text = QFontMetrics(font).elidedText(
            index.data(Qt::DisplayRole).toString(), Qt::ElideRight,
            textRect.width());
        painter->drawText(textRect, Qt::AlignLeft | Qt::AlignVCenter, text);
        painter->restore();
    }

    QSize sizeHint(const QStyleOptionViewItem &,
                   const QModelIndex &) const override
    {
        return {120, 20};
    }
};

class IoLedDelegate final : public QStyledItemDelegate
{
public:
    using QStyledItemDelegate::QStyledItemDelegate;

    void paint(QPainter *painter,
               const QStyleOptionViewItem &option,
               const QModelIndex &index) const override
    {
        const bool available = index.data(IoStateModel::AvailableRole).toBool();
        const bool on = index.data(IoStateModel::ValueRole).toBool();
        const QColor lampColor = available && on
            ? QColor(QStringLiteral("#4CAF50"))
            : QColor(QStringLiteral("#3c3c3c"));
        const QColor borderColor = available && on
            ? lampColor : QColor(QStringLiteral("#3e3e42"));
        const QColor textColor = available
            ? QColor(QStringLiteral("#999999"))
            : QColor(QStringLiteral("#666666"));

        painter->save();
        painter->setRenderHint(QPainter::Antialiasing, true);
        QRect lampRect(0, 0, 14, 14);
        lampRect.moveCenter(QPoint(option.rect.center().x(), option.rect.top() + 8));
        painter->setPen(QPen(borderColor, 1));
        painter->setBrush(lampColor);
        painter->drawEllipse(lampRect);

        QFont font;
        font.setPixelSize(10);
        painter->setFont(font);
        painter->setPen(textColor);
        const QRect labelRect(option.rect.left(), option.rect.top() + 20,
                              option.rect.width(), 20);
        painter->drawText(labelRect, Qt::AlignHCenter | Qt::AlignTop,
                          index.data(IoStateModel::NameRole).toString());
        painter->restore();
    }

    QSize sizeHint(const QStyleOptionViewItem &,
                   const QModelIndex &) const override
    {
        return {41, 45};
    }
};

QString connectionTone(ConnectionState state)
{
    switch (state) {
    case ConnectionState::Connected: return QStringLiteral("#4CAF50");
    case ConnectionState::Error:
    case ConnectionState::Disconnected: return QStringLiteral("#ff6b78");
    case ConnectionState::Connecting:
    case ConnectionState::OfflineStub: return QStringLiteral("#ffc857");
    }
    return QStringLiteral("#999999");
}

} // namespace

BottomMonitorPanel::BottomMonitorPanel(QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::BottomMonitorPanel)
    , m_ownedLogService(new AppLogService({}, this))
    , m_ownedEventStore(std::make_unique<RuntimeEventStore>())
{
    initialize(*m_ownedLogService, *m_ownedEventStore);
}

BottomMonitorPanel::BottomMonitorPanel(AppLogService &logService,
                                       QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::BottomMonitorPanel)
    , m_ownedEventStore(std::make_unique<RuntimeEventStore>())
{
    initialize(logService, *m_ownedEventStore);
}

BottomMonitorPanel::BottomMonitorPanel(AppLogService &logService,
                                       RuntimeEventStore &eventStore,
                                       QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::BottomMonitorPanel)
{
    initialize(logService, eventStore);
}

BottomMonitorPanel::~BottomMonitorPanel()
{
    ui->inputIoListView->viewport()->removeEventFilter(this);
    ui->outputIoListView->viewport()->removeEventFilter(this);
    delete ui;
}

void BottomMonitorPanel::activate()
{
    refreshNow();
    m_refreshTimer->start();
}

void BottomMonitorPanel::deactivate()
{
    m_refreshTimer->stop();
}

void BottomMonitorPanel::refreshNow()
{
    ++m_refreshCount;
    const RuntimeEventSnapshot snapshot = m_eventStore->snapshot();
    m_alarmModel->replaceAlarms(snapshot.alarms);
    m_ioStateModel->applySnapshot(snapshot.io, snapshot.connectionState,
                                  snapshot.connectionDetail);
    updateEmptyStates();
    updateIoPresentation();
}

bool BottomMonitorPanel::isRefreshActive() const
{
    return m_refreshTimer->isActive();
}

int BottomMonitorPanel::currentTab() const
{
    return ui->monitorStack->currentIndex();
}

LogModel &BottomMonitorPanel::logModel() noexcept
{
    return *m_logModel;
}

AlarmModel &BottomMonitorPanel::alarmModel() noexcept
{
    return *m_alarmModel;
}

IoStateModel &BottomMonitorPanel::ioStateModel() noexcept
{
    return *m_ioStateModel;
}

AppLogService &BottomMonitorPanel::logService() noexcept
{
    return *m_logService;
}

bool BottomMonitorPanel::eventFilter(QObject *watched, QEvent *event)
{
    if (event->type() == QEvent::Resize
        && (watched == ui->inputIoListView->viewport()
            || watched == ui->outputIoListView->viewport())) {
        syncIoGridGeometry();
    }
    return QWidget::eventFilter(watched, event);
}

void BottomMonitorPanel::initialize(AppLogService &logService,
                                    RuntimeEventStore &eventStore)
{
    m_logService = &logService;
    m_eventStore = &eventStore;
    ui->setupUi(this);

    auto *tabs = new QButtonGroup(this);
    tabs->setExclusive(true);
    tabs->addButton(ui->logTabButton, 0);
    tabs->addButton(ui->alarmTabButton, 1);
    tabs->addButton(ui->ioTabButton, 2);
    connect(tabs, &QButtonGroup::idClicked,
            ui->monitorStack, &QStackedWidget::setCurrentIndex);

    m_logModel = new LogModel(logService, 500, this);
    m_alarmModel = new AlarmModel(this);
    m_ioStateModel = new IoStateModel(this);
    ui->logListView->setModel(m_logModel);
    ui->alarmListView->setModel(m_alarmModel);
    ui->ioDetailListView->setModel(m_ioStateModel);
    ui->logListView->setItemDelegate(new TextLineDelegate(ui->logListView));
    ui->alarmListView->setItemDelegate(new TextLineDelegate(ui->alarmListView));
    ui->ioDetailListView->setItemDelegate(new TextLineDelegate(ui->ioDetailListView));

    m_inputProxy = new QSortFilterProxyModel(this);
    m_inputProxy->setSourceModel(m_ioStateModel);
    m_inputProxy->setFilterRole(IoStateModel::DirectionRole);
    m_inputProxy->setFilterFixedString(QStringLiteral("DI"));
    m_outputProxy = new QSortFilterProxyModel(this);
    m_outputProxy->setSourceModel(m_ioStateModel);
    m_outputProxy->setFilterRole(IoStateModel::DirectionRole);
    m_outputProxy->setFilterFixedString(QStringLiteral("DO"));
    ui->inputIoListView->setModel(m_inputProxy);
    ui->outputIoListView->setModel(m_outputProxy);
    ui->inputIoListView->setGridSize({41, 45});
    ui->outputIoListView->setGridSize({41, 45});
    ui->inputIoListView->setSpacing(0);
    ui->outputIoListView->setSpacing(0);
    ui->inputIoListView->setItemDelegate(new IoLedDelegate(ui->inputIoListView));
    ui->outputIoListView->setItemDelegate(new IoLedDelegate(ui->outputIoListView));
    ui->inputIoListView->viewport()->installEventFilter(this);
    ui->outputIoListView->viewport()->installEventFilter(this);
    syncIoGridGeometry();

    const auto updateEmpty = [this] { updateEmptyStates(); };
    connect(m_logModel, &QAbstractItemModel::rowsInserted, this, updateEmpty);
    connect(m_logModel, &QAbstractItemModel::rowsRemoved, this, updateEmpty);
    connect(m_logModel, &QAbstractItemModel::modelReset, this, updateEmpty);
    connect(m_alarmModel, &QAbstractItemModel::rowsInserted, this, updateEmpty);
    connect(m_alarmModel, &QAbstractItemModel::rowsRemoved, this, updateEmpty);
    connect(m_alarmModel, &QAbstractItemModel::modelReset, this, updateEmpty);
    connect(m_logModel, &QAbstractItemModel::rowsInserted, this,
            [this] {
                if (m_refreshTimer && m_refreshTimer->isActive()) {
                    ui->logListView->scrollToBottom();
                }
            });

    m_refreshTimer = new QTimer(this);
    m_refreshTimer->setObjectName(QStringLiteral("bottomMonitorRefreshTimer"));
    m_refreshTimer->setInterval(250);
    connect(m_refreshTimer, &QTimer::timeout,
            this, &BottomMonitorPanel::refreshNow);
    updateEmptyStates();
    refreshNow();
}

void BottomMonitorPanel::syncIoGridGeometry()
{
    const auto syncView = [](QListView *view) {
        const int itemCount = view->model() ? view->model()->rowCount() : 0;
        const int availableWidth = view->viewport()->width();
        if (itemCount <= 0 || availableWidth <= 0) return;

        const QSize gridSize(qMax(1, availableWidth / itemCount), 45);
        if (view->gridSize() != gridSize) view->setGridSize(gridSize);
    };

    syncView(ui->inputIoListView);
    syncView(ui->outputIoListView);
}

void BottomMonitorPanel::updateEmptyStates()
{
    const bool hasLogs = m_logModel->rowCount() > 0;
    ui->logEmptyLabel->setVisible(!hasLogs);
    ui->logListView->setVisible(hasLogs);
    const bool hasAlarms = m_alarmModel->rowCount() > 0;
    ui->alarmEmptyLabel->setVisible(!hasAlarms);
    ui->alarmListView->setVisible(hasAlarms);
}

void BottomMonitorPanel::updateIoPresentation()
{
    const QString summary = m_ioStateModel->connectionSummary();
    const QString tone = connectionTone(m_ioStateModel->connectionState());
    ui->ioConnectionLabel->setText(
        QStringLiteral("IO状态监控：%1").arg(summary));
    ui->ioConnectionLabel->setStyleSheet(
        QStringLiteral("color: %1; font: 12px Consolas;").arg(tone));
    const QString suffix = QStringLiteral(" · %1").arg(summary);
    ui->inputSignalTitleLabel->setText(QStringLiteral("输入信号%1").arg(suffix));
    ui->outputSignalTitleLabel->setText(QStringLiteral("输出信号%1").arg(suffix));
    const bool connected = m_ioStateModel->connectionState()
        == ConnectionState::Connected;
    ui->inputSignalTitleLabel->setStyleSheet(
        QStringLiteral("color: %1; font-size: 12px;")
            .arg(connected ? QStringLiteral("#4CAF50") : tone));
    ui->outputSignalTitleLabel->setStyleSheet(
        QStringLiteral("color: %1; font-size: 12px;")
            .arg(connected ? QStringLiteral("#999999") : tone));
}

} // namespace newvisi
