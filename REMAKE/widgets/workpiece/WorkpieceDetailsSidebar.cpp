#include "widgets/workpiece/WorkpieceDetailsSidebar.h"

#include "ui_WorkpieceDetailsSidebar.h"

#include <QFileInfo>
#include <QPainter>
#include <QPixmap>
#include <QResizeEvent>

namespace newvisi {
namespace {

QPixmap placeholderPixmap(const QSize &requestedSize, WorkpieceKind kind)
{
    const QSize size(qMax(120, requestedSize.width()), qMax(120, requestedSize.height()));
    QPixmap pixmap(size);
    pixmap.fill(Qt::transparent);
    QPainter painter(&pixmap);
    painter.setRenderHint(QPainter::Antialiasing, true);

    if (kind == WorkpieceKind::Pcd) {
        QFont font = painter.font();
        font.setPixelSize(28);
        font.setBold(true);
        painter.setFont(font);
        painter.setPen(QColor("#8a8a8a"));
        painter.drawText(pixmap.rect(), Qt::AlignCenter, QStringLiteral("PCD"));
        return pixmap;
    }

    const QPoint center(size.width() / 2, size.height() / 2);
    const int radius = qMax(35, qMin(size.width(), size.height()) / 4);
    const QPoint top(center.x(), center.y() - radius);
    const QPoint upperRight(center.x() + radius, center.y() - radius / 2);
    const QPoint lowerRight(center.x() + radius, center.y() + radius / 2);
    const QPoint bottom(center.x(), center.y() + radius);
    const QPoint lowerLeft(center.x() - radius, center.y() + radius / 2);
    const QPoint upperLeft(center.x() - radius, center.y() - radius / 2);
    QPolygon polygon;
    polygon << top << upperRight << lowerRight << bottom << lowerLeft << upperLeft;
    painter.setBrush(QColor("#2b2b2b"));
    painter.setPen(QPen(QColor("#666666"), 3));
    painter.drawPolygon(polygon);
    painter.drawLine(top, bottom);
    painter.drawLine(upperLeft, lowerRight);
    painter.drawLine(upperRight, lowerLeft);
    return pixmap;
}

} // namespace

WorkpieceDetailsSidebar::WorkpieceDetailsSidebar(QWidget *parent)
    : QFrame(parent)
    , ui(new Ui::WorkpieceDetailsSidebar)
{
    ui->setupUi(this);
    connect(ui->closeDetailPanelButton, &QToolButton::clicked,
            this, &WorkpieceDetailsSidebar::closeRequested);
    connect(ui->detailRenameButton, &QPushButton::clicked,
            this, &WorkpieceDetailsSidebar::renameRequested);
    connect(ui->detailDeleteButton, &QPushButton::clicked,
            this, &WorkpieceDetailsSidebar::deleteRequested);
    connect(ui->largePreviewButton, &QPushButton::clicked,
            this, &WorkpieceDetailsSidebar::largePreviewRequested);
    updateActionState();
}

WorkpieceDetailsSidebar::~WorkpieceDetailsSidebar()
{
    delete ui;
}

void WorkpieceDetailsSidebar::setState(const WorkpieceDetailsState &state)
{
    m_state = state;
    const bool hasEntry = m_state.entry.has_value();
    if (!hasEntry) {
        ui->selectedWorkpieceNameLabel->setText(QStringLiteral("未选择工件"));
        ui->workpieceNameValueLabel->setText(QStringLiteral("-"));
        ui->workpiecePathValueEdit->setPlainText(QStringLiteral("-"));
        ui->workpiecePathValueEdit->setToolTip({});
        ui->workpieceFormatValueLabel->setText(QStringLiteral("-"));
        ui->workpieceModifiedTimeValueLabel->setText(QStringLiteral("-"));
        ui->workpieceWeldSidecarValueLabel->setText(QStringLiteral("- / 0 条"));
    } else {
        const WorkpieceCatalogEntry &entry = *m_state.entry;
        ui->selectedWorkpieceNameLabel->setText(entry.name);
        ui->workpieceNameValueLabel->setText(entry.name);
        ui->workpiecePathValueEdit->setPlainText(entry.filePath);
        ui->workpiecePathValueEdit->setToolTip(entry.filePath);
        ui->workpieceFormatValueLabel->setText(workpieceMetaLabel(entry));
        ui->workpieceModifiedTimeValueLabel->setText(
            workpieceModifiedLabel(entry));
        ui->workpieceWeldSidecarValueLabel->setText(
            entry.hasWeldSidecar
                ? QStringLiteral("%1 / %2 条")
                      .arg(QFileInfo(entry.weldSidecarPath).fileName()).arg(entry.weldCount)
                : QStringLiteral("未发现关联焊缝文件 / 0 条"));
    }
    updatePreview();
    updateActionState();
}

void WorkpieceDetailsSidebar::setLargePreviewToolTip(const QString &toolTip)
{
    m_largePreviewToolTip = toolTip;
    ui->largePreviewButton->setToolTip(toolTip);
}

void WorkpieceDetailsSidebar::resizeEvent(QResizeEvent *event)
{
    QFrame::resizeEvent(event);
    updatePreview();
}

void WorkpieceDetailsSidebar::updatePreview()
{
    const QSize target = ui->workpiecePreviewLabel->size().expandedTo(QSize(120, 120));
    if (m_state.entry && !m_state.thumbnail.isNull()) {
        ui->workpiecePreviewLabel->setText({});
        ui->workpiecePreviewLabel->setPixmap(
            QPixmap::fromImage(m_state.thumbnail).scaled(
                target, Qt::KeepAspectRatio, Qt::SmoothTransformation));
        return;
    }

    ui->workpiecePreviewLabel->setPixmap({});
    if (!m_state.entry) {
        ui->workpiecePreviewLabel->setText(QStringLiteral("工件预览"));
    } else if (m_state.thumbnailState == QStringLiteral("failed")) {
        ui->workpiecePreviewLabel->setText(QStringLiteral("缩略图不可用"));
    } else {
        ui->workpiecePreviewLabel->setPixmap(
            placeholderPixmap(target, m_state.entry->kind));
    }
}

void WorkpieceDetailsSidebar::updateActionState()
{
    const bool enabled = m_state.entry.has_value() && !m_state.busy;
    ui->detailRenameButton->setEnabled(enabled);
    ui->detailDeleteButton->setEnabled(enabled);
    ui->largePreviewButton->setEnabled(enabled && !m_state.previewAlreadyOpen);
    ui->largePreviewButton->setToolTip(
        m_state.previewAlreadyOpen
            ? QStringLiteral("当前已在大窗口预览")
            : m_largePreviewToolTip);
}

} // namespace newvisi
