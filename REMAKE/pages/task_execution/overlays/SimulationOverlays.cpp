#include "pages/task_execution/overlays/SimulationOverlays.h"

#include "pages/task_execution/overlays/SimulationOverlayModel.h"

#include <QEvent>
#include <QFontMetrics>
#include <QHBoxLayout>
#include <QLabel>
#include <QPainter>
#include <QPaintEvent>
#include <QPolygonF>
#include <QPushButton>
#include <QResizeEvent>
#include <QSlider>
#include <QStyle>
#include <QStyleOptionSlider>
#include <QTimer>
#include <QVBoxLayout>

#include <algorithm>
#include <cmath>

namespace newvisi {
namespace {

constexpr int OverlayMargin = 15;
constexpr int SystemOverlayWidth = 180;
constexpr int SystemOverlayHeight = 193;
constexpr int PlaybackOverlayWidth = 330;
constexpr int PlaybackOverlayHeight = 94;
constexpr int ViewAxisSize = 92;
constexpr int FrameRateOverlayWidth = 92;
constexpr int FrameRateOverlayHeight = 22;
constexpr int TcpOverlayWidth = 330;
constexpr int TcpOverlayHeight = 68;

QFont overlayFont(int pixelSize, bool bold = false)
{
    QFont font(QStringLiteral("Segoe UI"));
    font.setPixelSize(pixelSize);
    font.setBold(bold);
    return font;
}

void repolish(QWidget *widget)
{
    widget->style()->unpolish(widget);
    widget->style()->polish(widget);
    widget->update();
}

} // namespace

SimulationSpeedControl::SimulationSpeedControl(QString label,
                                               QString objectNamePrefix,
                                               int value,
                                               QWidget *parent)
    : QWidget(parent)
    , m_nameLabel(new QLabel(std::move(label), this))
    , m_slider(new QSlider(Qt::Horizontal, this))
    , m_valueLabel(new QLabel(this))
{
    setObjectName(objectNamePrefix + QStringLiteral("Control"));
    setFixedHeight(20);
    setMinimumWidth(140);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    m_nameLabel->setObjectName(objectNamePrefix + QStringLiteral("NameLabel"));
    m_slider->setObjectName(objectNamePrefix + QStringLiteral("Slider"));
    m_valueLabel->setObjectName(objectNamePrefix + QStringLiteral("ValueLabel"));
    m_nameLabel->setFont(overlayFont(10));
    m_valueLabel->setFont(overlayFont(10));
    m_nameLabel->setStyleSheet(QStringLiteral("color: #d4d4d4; background: transparent;"));
    m_valueLabel->setStyleSheet(QStringLiteral("color: #d4d4d4; background: transparent;"));
    m_valueLabel->setAlignment(Qt::AlignCenter);
    m_slider->setRange(1, 10);
    m_slider->setValue(qBound(1, value, 10));
    m_slider->setFixedWidth(80);
    m_slider->setStyleSheet(QStringLiteral(
        "QSlider::groove:horizontal { height: 4px; background: #e6e6e6; }"
        "QSlider::sub-page:horizontal { background: #1177bb; }"
        "QSlider::add-page:horizontal { background: #e6e6e6; }"
        "QSlider::handle:horizontal { width: 10px; margin: -7px 0; "
        "background: #007acc; border: 0; }"));
    connect(m_slider, &QSlider::sliderPressed, this,
            [this] { setDragging(true); });
    connect(m_slider, &QSlider::sliderReleased, this,
            [this] { setDragging(false); });
    connect(m_slider, &QSlider::valueChanged, this, [this](int nextValue) {
        updateValueLabel();
        if (m_slider->isSliderDown()) emit valueEdited(nextValue);
    });
    connect(m_slider, &QSlider::sliderMoved, this,
            [this](int nextValue) { emit valueEdited(nextValue); });
    updateValueLabel();
}

int SimulationSpeedControl::value() const
{
    return m_slider->value();
}

void SimulationSpeedControl::setValue(int value)
{
    m_slider->setValue(qBound(m_slider->minimum(), value, m_slider->maximum()));
}

QPoint SimulationSpeedControl::valueLabelPosition() const
{
    return m_valueLabel->pos();
}

int SimulationSpeedControl::idleValueLabelX() const noexcept
{
    return qMax(0, width() - 14);
}

void SimulationSpeedControl::resizeEvent(QResizeEvent *event)
{
    QWidget::resizeEvent(event);
    updateChildGeometry();
}

void SimulationSpeedControl::setDragging(bool dragging)
{
    if (dragging == m_dragging) return;
    m_dragging = dragging;
    updateChildGeometry();
}

void SimulationSpeedControl::updateChildGeometry()
{
    constexpr int valueWidth = 14;
    const int nameWidth = qMin(48, qMax(42, width() - m_slider->width() - valueWidth - 3));
    m_nameLabel->setGeometry(0, 0, nameWidth, height());
    m_slider->setGeometry(nameWidth + 2, 0, 80, height());

    int valueX = idleValueLabelX();
    if (m_dragging) {
        QStyleOptionSlider option;
        option.initFrom(m_slider);
        option.orientation = Qt::Horizontal;
        option.minimum = m_slider->minimum();
        option.maximum = m_slider->maximum();
        option.sliderPosition = m_slider->value();
        option.sliderValue = m_slider->value();
        const QRect handle = m_slider->style()->subControlRect(
            QStyle::CC_Slider, &option, QStyle::SC_SliderHandle, m_slider);
        valueX = m_slider->x() + handle.center().x() - valueWidth / 2;
        valueX = qBound(m_slider->x(), valueX, width() - valueWidth);
    }
    m_valueLabel->setGeometry(valueX, 0, valueWidth, height());
}

void SimulationSpeedControl::updateValueLabel()
{
    m_valueLabel->setText(QString::number(m_slider->value()));
    updateChildGeometry();
}

SystemStatusOverlay::SystemStatusOverlay(SimulationOverlayModel &model,
                                         QWidget *parent)
    : QFrame(parent)
    , m_model(model)
{
    setObjectName(QStringLiteral("systemStatusOverlay"));
    setFixedSize(SystemOverlayWidth, SystemOverlayHeight);
    setAttribute(Qt::WA_TransparentForMouseEvents);
    setStyleSheet(QStringLiteral(
        "QFrame#systemStatusOverlay { background-color: rgba(30, 30, 30, 179); "
        "border: 1px solid #3e3e42; border-radius: 4px; }"
        "QLabel { background: transparent; border: 0; color: #d4d4d4; }"));

    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(10, 10, 10, 10);
    layout->setSpacing(6);
    auto *title = new QLabel(QStringLiteral("系统状态"), this);
    title->setObjectName(QStringLiteral("systemStatusTitle"));
    title->setFont(overlayFont(12, true));
    title->setFixedHeight(22);
    layout->addWidget(title);
    auto *separator = new QFrame(this);
    separator->setObjectName(QStringLiteral("systemStatusSeparator"));
    separator->setFixedHeight(1);
    separator->setStyleSheet(QStringLiteral("background: #555555; border: 0;"));
    layout->addWidget(separator);

    const QString names[] = {QStringLiteral("机器人"), QStringLiteral("焊机"),
                             QStringLiteral("全局相机"), QStringLiteral("局部相机"),
                             QStringLiteral("清枪装置"), QStringLiteral("气保压检测")};
    const QString objectNames[] = {QStringLiteral("robotStatusValue"),
                                   QStringLiteral("welderStatusValue"),
                                   QStringLiteral("globalCameraStatusValue"),
                                   QStringLiteral("localCameraStatusValue"),
                                   QStringLiteral("torchCleanerStatusValue"),
                                   QStringLiteral("gasPressureStatusValue")};
    for (int index = 0; index < 6; ++index) {
        auto *row = new QWidget(this);
        row->setFixedHeight(18);
        auto *rowLayout = new QHBoxLayout(row);
        rowLayout->setContentsMargins(0, 0, 0, 0);
        rowLayout->setSpacing(4);
        auto *nameLabel = new QLabel(names[index], row);
        nameLabel->setFont(overlayFont(12));
        m_valueLabels[index] = new QLabel(row);
        m_valueLabels[index]->setObjectName(objectNames[index]);
        m_valueLabels[index]->setFont(overlayFont(12));
        m_valueLabels[index]->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
        rowLayout->addWidget(nameLabel, 1);
        rowLayout->addWidget(m_valueLabels[index]);
        layout->addWidget(row);
    }
    connect(&m_model, &SimulationOverlayModel::systemStatusChanged,
            this, &SystemStatusOverlay::refresh);
    refresh();
}

void SystemStatusOverlay::refresh()
{
    const QString values[] = {m_model.robotStatus(), m_model.welderStatus(),
                              m_model.globalCameraStatus(), m_model.localCameraStatus(),
                              m_model.torchCleanerStatus(), m_model.gasPressureStatus()};
    for (int index = 0; index < 6; ++index) {
        m_valueLabels[index]->setText(values[index]);
        m_valueLabels[index]->setStyleSheet(
            QStringLiteral("color: %1; background: transparent; border: 0;")
                .arg(statusColor(values[index])));
    }
}

QString SystemStatusOverlay::statusColor(const QString &value)
{
    if (value == QStringLiteral("正常") || value == QStringLiteral("就绪")
        || value == QStringLiteral("仿真就绪") || value == QStringLiteral("仿真运行")) {
        return QStringLiteral("#4CAF50");
    }
    if (value == QStringLiteral("异常") || value == QStringLiteral("连接失败")) {
        return QStringLiteral("#F44336");
    }
    if (value == QStringLiteral("未接入") || value == QStringLiteral("未连接")
        || value == QStringLiteral("关闭") || value == QStringLiteral("离线预览")) {
        return QStringLiteral("#999999");
    }
    return QStringLiteral("#1177bb");
}

PlaybackOverlay::PlaybackOverlay(SimulationOverlayModel &model, QWidget *parent)
    : QFrame(parent)
    , m_model(model)
    , m_resetButton(nullptr)
    , m_stepBackwardButton(nullptr)
    , m_toggleButton(nullptr)
    , m_stepForwardButton(nullptr)
    , m_simulationSpeedControl(nullptr)
    , m_stepSpeedControl(nullptr)
    , m_stepAvailabilityLabel(nullptr)
{
    setObjectName(QStringLiteral("playbackOverlay"));
    setFixedSize(PlaybackOverlayWidth, PlaybackOverlayHeight);
    setStyleSheet(QStringLiteral(
        "QFrame#playbackOverlay { background-color: rgba(30, 30, 30, 179); "
        "border: 1px solid #3e3e42; border-radius: 4px; }"
        "QPushButton { min-width: 30px; max-width: 30px; min-height: 30px; "
        "max-height: 30px; border: 0; border-radius: 15px; background: #404040; "
        "color: #d4d4d4; font: bold 12px 'Segoe UI'; padding: 0; }"
        "QPushButton:hover { background: #094771; }"
        "QPushButton#playbackToggleButton[running=\"true\"] { color: #FFC107; }"
        "QPushButton#playbackToggleButton[running=\"false\"] { color: #1177bb; }"));
    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(10, 7, 10, 5);
    layout->setSpacing(3);

    auto *buttons = new QHBoxLayout;
    buttons->setContentsMargins(0, 0, 0, 0);
    buttons->setSpacing(15);
    buttons->addStretch();
    m_resetButton = createPlaybackButton(QStringLiteral("|<"),
                                         QStringLiteral("resetSimulationButton"),
                                         QStringLiteral("复位仿真"));
    m_stepBackwardButton = createPlaybackButton(QStringLiteral("<<"),
                                                QStringLiteral("stepBackwardButton"),
                                                QStringLiteral("步退：未接入"));
    m_toggleButton = createPlaybackButton(QStringLiteral(">"),
                                          QStringLiteral("playbackToggleButton"),
                                          QStringLiteral("播放/暂停"));
    m_stepForwardButton = createPlaybackButton(QStringLiteral(">>"),
                                               QStringLiteral("stepForwardButton"),
                                               QStringLiteral("步进：未接入"));
    buttons->addWidget(m_resetButton);
    buttons->addWidget(m_stepBackwardButton);
    buttons->addWidget(m_toggleButton);
    buttons->addWidget(m_stepForwardButton);
    buttons->addStretch();
    layout->addLayout(buttons);

    auto *speeds = new QHBoxLayout;
    speeds->setContentsMargins(0, 0, 0, 0);
    speeds->setSpacing(15);
    m_simulationSpeedControl = new SimulationSpeedControl(
        QStringLiteral("仿真速度"), QStringLiteral("simulationSpeed"),
        m_model.simulationSpeed(), this);
    m_stepSpeedControl = new SimulationSpeedControl(
        QStringLiteral("步进速度"), QStringLiteral("stepSpeed"),
        m_model.stepSpeed(), this);
    speeds->addWidget(m_simulationSpeedControl, 1);
    speeds->addWidget(m_stepSpeedControl, 1);
    layout->addLayout(speeds);

    m_stepAvailabilityLabel = new QLabel(QStringLiteral("步退/步进：未接入"), this);
    m_stepAvailabilityLabel->setObjectName(QStringLiteral("stepAvailabilityLabel"));
    m_stepAvailabilityLabel->setFont(overlayFont(9));
    m_stepAvailabilityLabel->setAlignment(Qt::AlignCenter);
    m_stepAvailabilityLabel->setStyleSheet(
        QStringLiteral("color: #FFC107; background: transparent; border: 0;"));
    layout->addWidget(m_stepAvailabilityLabel);

    connect(m_resetButton, &QPushButton::clicked,
            &m_model, &SimulationOverlayModel::resetSimulation);
    connect(m_stepBackwardButton, &QPushButton::clicked,
            &m_model, &SimulationOverlayModel::requestStepBackward);
    connect(m_toggleButton, &QPushButton::clicked,
            &m_model, &SimulationOverlayModel::togglePlayback);
    connect(m_stepForwardButton, &QPushButton::clicked,
            &m_model, &SimulationOverlayModel::requestStepForward);
    connect(m_simulationSpeedControl, &SimulationSpeedControl::valueEdited,
            &m_model, &SimulationOverlayModel::setSimulationSpeed);
    connect(m_stepSpeedControl, &SimulationSpeedControl::valueEdited,
            &m_model, &SimulationOverlayModel::setStepSpeed);
    connect(&m_model, &SimulationOverlayModel::playbackChanged,
            this, &PlaybackOverlay::refreshPlayback);
    connect(&m_model, &SimulationOverlayModel::speedChanged,
            this, &PlaybackOverlay::refreshSpeeds);
    connect(&m_model, &SimulationOverlayModel::actionFeedbackChanged,
            this, &PlaybackOverlay::refreshFeedback);
    refreshPlayback();
    refreshSpeeds();
}

QPushButton *PlaybackOverlay::createPlaybackButton(const QString &text,
                                                   const QString &objectName,
                                                   const QString &toolTip)
{
    auto *button = new QPushButton(text, this);
    button->setObjectName(objectName);
    button->setToolTip(toolTip);
    button->setStatusTip(toolTip);
    button->setAccessibleName(toolTip);
    button->setFocusPolicy(Qt::StrongFocus);
    return button;
}

void PlaybackOverlay::refreshPlayback()
{
    const bool running = m_model.playbackRunning();
    m_toggleButton->setProperty("running", running);
    m_toggleButton->setText(running ? QStringLiteral("II") : QStringLiteral(">"));
    m_toggleButton->setAccessibleName(running ? QStringLiteral("暂停仿真")
                                               : QStringLiteral("播放仿真"));
    repolish(m_toggleButton);
}

void PlaybackOverlay::refreshSpeeds()
{
    m_simulationSpeedControl->setValue(m_model.simulationSpeed());
    m_stepSpeedControl->setValue(m_model.stepSpeed());
}

void PlaybackOverlay::refreshFeedback(const QString &feedback)
{
    setToolTip(feedback);
    m_toggleButton->setToolTip(feedback.isEmpty() ? QStringLiteral("播放/暂停") : feedback);
}

ViewAxisOverlay::ViewAxisOverlay(SimulationOverlayModel &model, QWidget *parent)
    : QFrame(parent)
    , m_model(model)
    , m_azimuth(model.cameraAzimuth())
    , m_elevation(model.cameraElevation())
{
    setObjectName(QStringLiteral("viewAxisOverlay"));
    setFixedSize(ViewAxisSize, ViewAxisSize);
    setAttribute(Qt::WA_TransparentForMouseEvents);
    connect(&m_model, &SimulationOverlayModel::cameraChanged,
            this, &ViewAxisOverlay::setOrientation);
}

QString ViewAxisOverlay::orientationText() const
{
    double normalized = std::fmod(m_azimuth, 360.0);
    if (normalized < 0.0) normalized += 360.0;
    return QStringLiteral("%1° / %2°")
        .arg(qRound(normalized)).arg(qRound(m_elevation));
}

void ViewAxisOverlay::paintEvent(QPaintEvent *event)
{
    Q_UNUSED(event)
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing, true);
    painter.setPen(QPen(QColor(QStringLiteral("#3e3e42")), 1));
    painter.setBrush(QColor(30, 30, 30, 179));
    painter.drawRoundedRect(rect().adjusted(0, 0, -1, -1), 4, 4);

    constexpr double pi = 3.14159265358979323846;
    const double azimuthRadians = m_azimuth * pi / 180.0;
    const double elevationRadians = m_elevation * pi / 180.0;
    const QPointF origin(width() / 2.0, 47.0);
    constexpr double axisLength = 29.0;
    const QPointF tips[] = {
        origin + QPointF(-std::sin(azimuthRadians) * axisLength,
                         std::sin(elevationRadians) * std::cos(azimuthRadians) * axisLength),
        origin + QPointF(std::cos(azimuthRadians) * axisLength,
                         std::sin(elevationRadians) * std::sin(azimuthRadians) * axisLength),
        origin + QPointF(0.0, -std::cos(elevationRadians) * axisLength)};
    const QColor colors[] = {QColor(QStringLiteral("#ff5b5b")),
                             QColor(QStringLiteral("#54d477")),
                             QColor(QStringLiteral("#4da3ff"))};
    const QString labels[] = {QStringLiteral("X"), QStringLiteral("Y"),
                              QStringLiteral("Z")};

    const auto drawArrow = [&painter](const QPointF &from, const QPointF &to,
                                      const QColor &color) {
        const QPointF delta = to - from;
        const double length = std::hypot(delta.x(), delta.y());
        painter.setPen(QPen(color, 2));
        painter.setBrush(color);
        if (length < 4.0) {
            painter.drawEllipse(from, 3, 3);
            return;
        }
        painter.drawLine(from, to);
        const double angle = std::atan2(delta.y(), delta.x());
        constexpr double head = 6.0;
        QPolygonF arrowHead;
        arrowHead << to
                  << QPointF(to.x() - head * std::cos(angle - pi / 6.0),
                             to.y() - head * std::sin(angle - pi / 6.0))
                  << QPointF(to.x() - head * std::cos(angle + pi / 6.0),
                             to.y() - head * std::sin(angle + pi / 6.0));
        painter.drawPolygon(arrowHead);
    };

    for (int index = 0; index < 3; ++index) drawArrow(origin, tips[index], colors[index]);
    painter.setPen(Qt::NoPen);
    painter.setBrush(QColor(QStringLiteral("#d4d4d4")));
    painter.drawEllipse(origin, 3, 3);
    painter.setFont(overlayFont(10, true));
    for (int index = 0; index < 3; ++index) {
        painter.setPen(colors[index]);
        const QRect textBounds = QFontMetrics(painter.font()).boundingRect(labels[index]);
        const int x = qBound(2, qRound(tips[index].x() - textBounds.width() / 2.0),
                             width() - textBounds.width() - 2);
        const int y = qBound(1, qRound(tips[index].y() - textBounds.height() / 2.0),
                             66 - textBounds.height());
        painter.drawText(QPoint(x, y + textBounds.height()), labels[index]);
    }
    painter.setPen(QColor(QStringLiteral("#999999")));
    painter.setFont(overlayFont(10));
    painter.drawText(QRect(2, height() - 17, width() - 4, 14),
                     Qt::AlignHCenter | Qt::AlignVCenter, orientationText());
}

void ViewAxisOverlay::setOrientation(double azimuth, double elevation)
{
    if (qFuzzyCompare(m_azimuth + 1.0, azimuth + 1.0)
        && qFuzzyCompare(m_elevation + 1.0, elevation + 1.0)) {
        return;
    }
    m_azimuth = azimuth;
    m_elevation = elevation;
    update();
}

FrameRateOverlay::FrameRateOverlay(SimulationOverlayModel &model, QWidget *parent)
    : QFrame(parent)
    , m_model(model)
    , m_valueLabel(new QLabel(this))
{
    setObjectName(QStringLiteral("frameRateOverlay"));
    setFixedSize(FrameRateOverlayWidth, FrameRateOverlayHeight);
    setAttribute(Qt::WA_TransparentForMouseEvents);
    setStyleSheet(QStringLiteral(
        "QFrame#frameRateOverlay { background-color: rgba(30, 30, 30, 179); "
        "border: 1px solid #3e3e42; border-radius: 4px; }"
        "QLabel { background: transparent; border: 0; color: #999999; }"));
    m_valueLabel->setObjectName(QStringLiteral("framesPerSecondText"));
    m_valueLabel->setFont(overlayFont(10));
    m_valueLabel->setAlignment(Qt::AlignCenter);
    auto *layout = new QHBoxLayout(this);
    layout->setContentsMargins(6, 0, 6, 0);
    layout->addWidget(m_valueLabel);
    connect(&m_model, &SimulationOverlayModel::framesPerSecondChanged,
            this, &FrameRateOverlay::refresh);
    refresh();
}

void FrameRateOverlay::refresh()
{
    m_valueLabel->setText(m_model.framesPerSecondText());
}

TcpTelemetryOverlay::TcpTelemetryOverlay(SimulationOverlayModel &model,
                                         QWidget *parent)
    : QFrame(parent)
    , m_model(model)
    , m_tcpLabel(new QLabel(this))
    , m_electricLabel(new QLabel(this))
    , m_sourceLabel(new QLabel(this))
{
    setObjectName(QStringLiteral("tcpTelemetryOverlay"));
    setFixedSize(TcpOverlayWidth, TcpOverlayHeight);
    setAttribute(Qt::WA_TransparentForMouseEvents);
    setStyleSheet(QStringLiteral(
        "QFrame#tcpTelemetryOverlay { background-color: rgba(30, 30, 30, 179); "
        "border: 1px solid #3e3e42; border-radius: 4px; }"
        "QLabel { background: transparent; border: 0; }"));
    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(10, 10, 10, 10);
    layout->setSpacing(5);
    m_tcpLabel->setObjectName(QStringLiteral("tcpTelemetryText"));
    m_tcpLabel->setFont(QFont(QStringLiteral("Consolas"), 8));
    m_tcpLabel->setStyleSheet(QStringLiteral("color: #d4d4d4;"));
    m_tcpLabel->setTextInteractionFlags(Qt::NoTextInteraction);
    layout->addWidget(m_tcpLabel);
    auto *bottom = new QHBoxLayout;
    bottom->setContentsMargins(0, 0, 0, 0);
    bottom->setSpacing(12);
    m_electricLabel->setObjectName(QStringLiteral("electricTelemetryText"));
    m_sourceLabel->setObjectName(QStringLiteral("telemetrySourceText"));
    m_electricLabel->setFont(overlayFont(10));
    m_sourceLabel->setFont(overlayFont(10));
    m_electricLabel->setStyleSheet(QStringLiteral("color: #999999;"));
    bottom->addWidget(m_electricLabel, 1);
    bottom->addWidget(m_sourceLabel);
    layout->addLayout(bottom);
    connect(&m_model, &SimulationOverlayModel::telemetryChanged,
            this, &TcpTelemetryOverlay::refresh);
    refresh();
}

void TcpTelemetryOverlay::refresh()
{
    m_tcpLabel->setText(QFontMetrics(m_tcpLabel->font()).elidedText(
        m_model.tcpText(), Qt::ElideRight, 310));
    m_tcpLabel->setToolTip(m_model.tcpText());
    m_electricLabel->setText(m_model.electricText());
    m_sourceLabel->setText(m_model.telemetrySourceText());
    QString color = QStringLiteral("#FFC107");
    if (m_model.telemetryTone() == QStringLiteral("ok")) color = QStringLiteral("#4CAF50");
    if (m_model.telemetryTone() == QStringLiteral("error")) color = QStringLiteral("#F44336");
    m_sourceLabel->setStyleSheet(QStringLiteral("color: %1;").arg(color));
}

SimulationOverlays::SimulationOverlays(QWidget &viewportHost,
                                       SimulationOverlayModel &model,
                                       QObject *parent)
    : QObject(parent)
    , m_viewportHost(viewportHost)
    , m_systemStatus(new SystemStatusOverlay(model, &viewportHost))
    , m_playback(new PlaybackOverlay(model, &viewportHost))
    , m_viewAxis(new ViewAxisOverlay(model, &viewportHost))
    , m_frameRate(new FrameRateOverlay(model, &viewportHost))
    , m_tcpTelemetry(new TcpTelemetryOverlay(model, &viewportHost))
{
    m_viewportHost.installEventFilter(this);
    syncGeometry();
    QTimer::singleShot(0, this, &SimulationOverlays::syncGeometry);
}

void SimulationOverlays::syncGeometry()
{
    const QRect area = m_viewportHost.contentsRect();
    m_systemStatus->move(area.left() + OverlayMargin, area.top() + OverlayMargin);
    m_playback->move(area.left() + (area.width() - PlaybackOverlayWidth) / 2,
                     area.top() + OverlayMargin);
    m_viewAxis->move(area.right() - OverlayMargin - ViewAxisSize + 1,
                     area.top() + OverlayMargin);
    m_frameRate->move(area.right() - OverlayMargin - FrameRateOverlayWidth + 1,
                      area.top() + OverlayMargin + ViewAxisSize + 6);
    m_tcpTelemetry->move(area.right() - OverlayMargin - TcpOverlayWidth + 1,
                         area.bottom() - OverlayMargin - TcpOverlayHeight + 1);
    m_systemStatus->raise();
    m_playback->raise();
    m_viewAxis->raise();
    m_frameRate->raise();
    m_tcpTelemetry->raise();
}

bool SimulationOverlays::eventFilter(QObject *watched, QEvent *event)
{
    if (watched == &m_viewportHost
        && (event->type() == QEvent::Resize || event->type() == QEvent::Show
            || event->type() == QEvent::LayoutRequest)) {
        syncGeometry();
    }
    return QObject::eventFilter(watched, event);
}

} // namespace newvisi
