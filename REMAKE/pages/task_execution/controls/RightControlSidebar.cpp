#include "pages/task_execution/controls/RightControlSidebar.h"

#include "pages/task_execution/SimulationController.h"
#include "pages/task_execution/TaskExecutionController.h"
#include "pages/task_execution/SimulationModelListModel.h"
#include "ui_RightControlSidebar.h"

#include <QAbstractButton>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QEvent>
#include <QHeaderView>
#include <QSizePolicy>
#include <QStyle>
#include <QTableView>
#include <QToolButton>

namespace newvisi {

RightControlSidebar::RightControlSidebar(TaskExecutionController &controller,
                                         SimulationController &simulation,
                                         QWidget *parent)
    : QWidget(parent)
    , ui(new Ui::RightControlSidebar)
    , m_controller(controller)
    , m_simulation(simulation)
{
    ui->setupUi(this);
    setObjectName(QStringLiteral("rightControlSidebarPanel"));

    connectSection(ui->cameraSectionHeader, ui->cameraSectionBody);
    connectSection(ui->simulationModelSectionHeader, ui->simulationModelSectionBody);
    connectSection(ui->simulationJointSectionHeader, ui->simulationJointSectionBody);
    connectSection(ui->executionSectionHeader, ui->executionSectionBody);
    connectSection(ui->weldingParametersSectionHeader, ui->weldingParametersSectionBody);
    connectSection(ui->axisJogSectionHeader, ui->axisJogSectionBody);
    connectSection(ui->axisMonitorSectionHeader, ui->axisMonitorSectionBody);

    ui->simulationModelCombo->setModel(&m_simulation.modelList());
    ui->axisMonitorTable->setModel(&m_controller.axisMonitorModel());
    ui->axisMonitorTable->horizontalHeader()->setSectionResizeMode(QHeaderView::Stretch);
    ui->axisMonitorTable->verticalHeader()->hide();

    connect(ui->capturePointCloudButton, &QAbstractButton::clicked, this, [this] {
        m_controller.capturePointCloud(ui->overlayPointCloudCheck->isChecked());
    });
    connect(ui->openCaptureResultButton, &QAbstractButton::clicked,
            &m_controller, &TaskExecutionController::openCaptureResult);
    connect(ui->clearCaptureOverlayButton, &QAbstractButton::clicked, this, [this] {
        m_controller.setCaptureOverlayVisible(false);
    });
    connect(ui->loadSimulationModelButton, &QAbstractButton::clicked, this, [this] {
        const QModelIndex index = m_simulation.modelList().index(
            ui->simulationModelCombo->currentIndex(), 0);
        m_controller.loadSimulationModel(
            index.data(SimulationModelListModel::KeyRole).toString());
    });
    connect(ui->resetSimulationButton, &QAbstractButton::clicked,
            &m_controller, &TaskExecutionController::resetSimulation);
    connect(ui->applySimulationJointsButton, &QAbstractButton::clicked, this, [this] {
        m_controller.applySimulationJointTargets(jointTargets());
    });
    connect(ui->startTaskButton, &QAbstractButton::clicked,
            &m_controller, &TaskExecutionController::startRealTask);
    connect(ui->pauseTaskButton, &QAbstractButton::clicked,
            &m_controller, &TaskExecutionController::pauseExecution);
    connect(ui->resumeTaskButton, &QAbstractButton::clicked,
            &m_controller, &TaskExecutionController::resumeExecution);
    connect(ui->stopTaskButton, &QAbstractButton::clicked,
            &m_controller, &TaskExecutionController::emergencyStop);
    connect(ui->runSimulationButton, &QAbstractButton::clicked,
            &m_controller, &TaskExecutionController::startSimulationPreview);

    connectJogButton(ui->jogWxMinusButton, QStringLiteral("W.X"), -1);
    connectJogButton(ui->jogWxPlusButton, QStringLiteral("W.X"), 1);
    connectJogButton(ui->jogWyMinusButton, QStringLiteral("W.Y"), -1);
    connectJogButton(ui->jogWyPlusButton, QStringLiteral("W.Y"), 1);
    connectJogButton(ui->jogWzMinusButton, QStringLiteral("W.Z"), -1);
    connectJogButton(ui->jogWzPlusButton, QStringLiteral("W.Z"), 1);
    connectJogButton(ui->jogWaMinusButton, QStringLiteral("W.A"), -1);
    connectJogButton(ui->jogWaPlusButton, QStringLiteral("W.A"), 1);
    connectJogButton(ui->jogWbMinusButton, QStringLiteral("W.B"), -1);
    connectJogButton(ui->jogWbPlusButton, QStringLiteral("W.B"), 1);
    connectJogButton(ui->jogWcMinusButton, QStringLiteral("W.C"), -1);
    connectJogButton(ui->jogWcPlusButton, QStringLiteral("W.C"), 1);
    connectJogButton(ui->jogGxMinusButton, QStringLiteral("G.X"), -1);
    connectJogButton(ui->jogGxPlusButton, QStringLiteral("G.X"), 1);
    connectJogButton(ui->jogGyMinusButton, QStringLiteral("G.Y"), -1);
    connectJogButton(ui->jogGyPlusButton, QStringLiteral("G.Y"), 1);

    connect(&m_controller, &TaskExecutionController::presentationChanged,
            this, &RightControlSidebar::updatePresentation);
    connect(&m_controller, &TaskExecutionController::configurationChanged,
            this, &RightControlSidebar::updateConfiguration);
    connect(&m_simulation, &SimulationController::currentModelChanged,
            this, [this](const QString &key) {
                const int row = m_simulation.modelList().indexOfKey(key);
                if (row >= 0) ui->simulationModelCombo->setCurrentIndex(row);
            });
    connect(&m_simulation.modelList(), &QAbstractItemModel::modelReset,
            this, [this] {
                const QString key = m_simulation.currentModelKey().isEmpty()
                    ? m_simulation.defaultModelKey() : m_simulation.currentModelKey();
                const int row = m_simulation.modelList().indexOfKey(key);
                if (row >= 0) ui->simulationModelCombo->setCurrentIndex(row);
                updatePresentation();
            });

    updateConfiguration();
    updatePresentation();
}

RightControlSidebar::~RightControlSidebar()
{
    delete ui;
}

void RightControlSidebar::connectSection(QToolButton *header, QWidget *body)
{
    if (!header || !body) return;
    header->setIcon(style()->standardIcon(QStyle::SP_ArrowUp));
    header->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
    header->setLayoutDirection(Qt::RightToLeft);
    header->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    header->setChecked(true);
    body->setVisible(true);
    m_sections.insert(header, body);
    connect(header, &QToolButton::toggled, this, [this, header, body](bool expanded) {
        body->setVisible(expanded);
        header->setIcon(style()->standardIcon(expanded ? QStyle::SP_ArrowUp
                                                       : QStyle::SP_ArrowDown));
        ui->rightControlScrollContents->adjustSize();
    });
}

QList<QToolButton *> RightControlSidebar::sectionHeaders() const
{
    return {ui->cameraSectionHeader,
            ui->simulationModelSectionHeader,
            ui->simulationJointSectionHeader,
            ui->executionSectionHeader,
            ui->weldingParametersSectionHeader,
            ui->axisJogSectionHeader,
            ui->axisMonitorSectionHeader};
}

bool RightControlSidebar::isSectionExpanded(const QString &headerObjectName) const
{
    for (auto iterator = m_sections.constBegin(); iterator != m_sections.constEnd(); ++iterator) {
        if (iterator.key()->objectName() == headerObjectName) return iterator.key()->isChecked();
    }
    return false;
}

void RightControlSidebar::connectJogButton(QAbstractButton *button,
                                           const QString &axis, int direction)
{
    if (!button) return;
    m_jogButtons.append(button);
    button->installEventFilter(this);
    connect(button, &QAbstractButton::pressed, this, [this, axis, direction] {
        m_controller.beginJog(axis, direction);
    });
    connect(button, &QAbstractButton::released, this, [this] {
        m_controller.endJog(QStringLiteral("按钮释放"));
    });
}

bool RightControlSidebar::event(QEvent *event)
{
    if (event && (event->type() == QEvent::WindowDeactivate
                  || event->type() == QEvent::Hide
                  || event->type() == QEvent::FocusOut)) {
        m_controller.endJog(event->type() == QEvent::WindowDeactivate
                                ? QStringLiteral("窗口失活")
                                : QStringLiteral("控件失焦"));
    }
    return QWidget::event(event);
}

bool RightControlSidebar::eventFilter(QObject *watched, QEvent *event)
{
    auto *button = qobject_cast<QAbstractButton *>(watched);
    if (button && m_jogButtons.contains(button) && event
        && (event->type() == QEvent::FocusOut
            || event->type() == QEvent::Hide
            || event->type() == QEvent::WindowDeactivate)) {
        m_controller.endJog(event->type() == QEvent::WindowDeactivate
                                ? QStringLiteral("窗口失活")
                                : QStringLiteral("点动按钮失焦"));
    }
    return QWidget::eventFilter(watched, event);
}

QVector<double> RightControlSidebar::jointTargets() const
{
    return {ui->joint1Spin->value(), ui->joint2Spin->value(),
            ui->joint3Spin->value(), ui->joint4Spin->value(),
            ui->joint5Spin->value(), ui->joint6Spin->value()};
}

void RightControlSidebar::updateConfiguration()
{
    const QVariantMap values = m_controller.weldingParameters();
    if (values.isEmpty()) return;
    ui->weldingCurrentSpin->setValue(values.value(QStringLiteral("welding_current")).toDouble());
    ui->weldingVoltageSpin->setValue(values.value(QStringLiteral("welding_voltage")).toDouble());
    ui->weldingSpeedSpin->setValue(values.value(QStringLiteral("welding_speed")).toDouble());
    ui->weaveAmplitudeSpin->setValue(values.value(QStringLiteral("weave_amplitude")).toDouble());
}

void RightControlSidebar::updatePresentation()
{
    ui->captureStatusLabel->setText(m_controller.captureStatusText());
    ui->executionStatusLabel->setText(
        QStringLiteral("当前状态：%1").arg(m_controller.executionStatusText()));
    ui->executionModeLabel->setText(
        QStringLiteral("动作来源：%1").arg(m_controller.executionModeText()));

    ui->capturePointCloudButton->setEnabled(m_controller.canCapture());
    ui->capturePointCloudButton->setText(
        m_controller.captureState() == TaskExecutionController::CaptureState::Capturing
            ? QStringLiteral("采集中…") : QStringLiteral("拍照保存"));
    ui->openCaptureResultButton->setEnabled(m_controller.canOpenCaptureResult());
    ui->clearCaptureOverlayButton->setEnabled(m_controller.canClearCaptureOverlay());
    ui->overlayPointCloudCheck->setEnabled(m_controller.captureState()
                                           != TaskExecutionController::CaptureState::Capturing);

    const SimulationController::State simulationState = m_simulation.state();
    const bool simulationReady = simulationState == SimulationController::State::OfflineReady
        || simulationState == SimulationController::State::Paused
        || simulationState == SimulationController::State::Running;
    ui->simulationModelCombo->setEnabled(m_controller.isActive()
                                         && !m_simulation.isLoading()
                                         && !m_controller.canStop());
    ui->loadSimulationModelButton->setEnabled(
        m_controller.isActive() && !m_simulation.isLoading()
        && !m_controller.canStop()
        && ui->simulationModelCombo->count() > 0);
    ui->resetSimulationButton->setEnabled(m_controller.isActive() && simulationReady);
    ui->applySimulationJointsButton->setEnabled(m_controller.isActive() && simulationReady);

    ui->startTaskButton->setEnabled(m_controller.canStartRealTask());
    ui->pauseTaskButton->setEnabled(m_controller.canPause());
    ui->resumeTaskButton->setEnabled(m_controller.canResume());
    ui->stopTaskButton->setEnabled(m_controller.canStop()
                                   || !m_controller.activeJogAxis().isEmpty());
    ui->runSimulationButton->setEnabled(m_controller.canStartSimulation());

    for (QAbstractButton *button : m_jogButtons) {
        button->setEnabled(m_controller.jogAvailable());
    }
    ui->axisJogStatusLabel->setText(
        m_controller.jogAvailable() ? QStringLiteral("持续点动：按住运动，松开即停")
                                    : QStringLiteral("机器人点动后端未接入"));
}

} // namespace newvisi
