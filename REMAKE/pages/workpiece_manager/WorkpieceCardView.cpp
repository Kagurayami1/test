#include "pages/workpiece_manager/WorkpieceCardView.h"

#include "pages/workpiece_manager/WorkpieceCatalogModel.h"

#include <QPainter>
#include <QResizeEvent>
#include <QStyle>
#include <QStyledItemDelegate>

namespace newvisi {
namespace {

class WorkpieceCardDelegate final : public QStyledItemDelegate
{
public:
    explicit WorkpieceCardDelegate(QObject *parent = nullptr)
        : QStyledItemDelegate(parent)
    {
    }

    void paint(QPainter *painter,
               const QStyleOptionViewItem &option,
               const QModelIndex &index) const override
    {
        painter->save();
        painter->setRenderHint(QPainter::Antialiasing, true);

        QRect card = option.rect.adjusted(10, 10, -10, -10);
        card.setHeight(qMin(236, card.height()));
        const bool selected = option.state.testFlag(QStyle::State_Selected);
        const bool hovered = option.state.testFlag(QStyle::State_MouseOver);

        painter->setPen(QPen(QColor(selected ? "#1177bb" : (hovered ? "#666666" : "#3e3e42")),
                             selected ? 2 : 1));
        painter->setBrush(QColor("#2d2d30"));
        painter->drawRoundedRect(card.adjusted(0, 0, -1, -1), 6, 6);

        QRect thumbnail(card.left() + 1, card.top() + 1, card.width() - 2, 140);
        painter->setPen(QPen(QColor("#3e3e42"), 1));
        painter->setBrush(QColor("#1e1e1e"));
        painter->drawRect(thumbnail.adjusted(0, 0, -1, -1));

        const QString kind = index.data(WorkpieceCatalogModel::KindRole).toString();
        const QImage image = index.data(WorkpieceCatalogModel::ThumbnailRole).value<QImage>();
        if (!image.isNull()) {
            const QRect target = QStyle::alignedRect(
                Qt::LeftToRight, Qt::AlignCenter,
                image.size().scaled(thumbnail.adjusted(8, 8, -8, -8).size(),
                                    Qt::KeepAspectRatio),
                thumbnail.adjusted(8, 8, -8, -8));
            painter->drawImage(target, image);
        } else if (kind == QStringLiteral("PCD")) {
            QFont pcdFont = option.font;
            pcdFont.setPixelSize(24);
            pcdFont.setBold(true);
            painter->setFont(pcdFont);
            painter->setPen(QColor("#9a9a9a"));
            painter->drawText(thumbnail, Qt::AlignCenter, QStringLiteral("PCD"));
        } else {
            drawCube(painter, thumbnail.center(), qMin(thumbnail.width(), thumbnail.height()) / 4);
            if (index.data(WorkpieceCatalogModel::ThumbnailStateRole).toString()
                == QStringLiteral("loading")) {
                QFont loadingFont = option.font;
                loadingFont.setPixelSize(11);
                painter->setFont(loadingFont);
                painter->setPen(QColor("#9a9a9a"));
                painter->drawText(thumbnail.adjusted(0, 96, 0, 0),
                                  Qt::AlignHCenter | Qt::AlignTop,
                                  QStringLiteral("Loading"));
            }
        }

        if (index.data(WorkpieceCatalogModel::HasWeldSidecarRole).toBool()) {
            const QString badgeText = QStringLiteral("%1 条焊缝")
                                          .arg(index.data(WorkpieceCatalogModel::WeldCountRole).toInt());
            QFont badgeFont = option.font;
            badgeFont.setPixelSize(11);
            painter->setFont(badgeFont);
            const int badgeWidth = painter->fontMetrics().horizontalAdvance(badgeText) + 14;
            const QRect badge(thumbnail.right() - badgeWidth - 8, thumbnail.top() + 8,
                              badgeWidth, 22);
            painter->setPen(QColor("#4CAF50"));
            painter->setBrush(QColor("#253b2a"));
            painter->drawRoundedRect(badge, 3, 3);
            painter->drawText(badge, Qt::AlignCenter, badgeText);
        }

        const int textLeft = card.left() + 12;
        const int textWidth = card.width() - 24;
        QFont nameFont = option.font;
        nameFont.setPixelSize(13);
        nameFont.setBold(true);
        painter->setFont(nameFont);
        painter->setPen(Qt::white);
        const QString name = painter->fontMetrics().elidedText(
            index.data(WorkpieceCatalogModel::NameRole).toString(), Qt::ElideRight, textWidth);
        painter->drawText(QRect(textLeft, thumbnail.bottom() + 12, textWidth, 20),
                          Qt::AlignLeft | Qt::AlignVCenter, name);

        QFont smallFont = option.font;
        smallFont.setPixelSize(11);
        painter->setFont(smallFont);
        painter->setPen(QColor("#999999"));
        const QString meta = painter->fontMetrics().elidedText(
            index.data(WorkpieceCatalogModel::MetaRole).toString(), Qt::ElideRight, textWidth);
        painter->drawText(QRect(textLeft, thumbnail.bottom() + 37, textWidth, 18),
                          Qt::AlignLeft | Qt::AlignVCenter, meta);

        const int footerY = card.bottom() - 25;
        const QString modified = painter->fontMetrics().elidedText(
            index.data(WorkpieceCatalogModel::ModifiedLabelRole).toString(),
            Qt::ElideRight, textWidth - 50);
        painter->drawText(QRect(textLeft, footerY, textWidth - 50, 18),
                          Qt::AlignLeft | Qt::AlignVCenter, modified);
        painter->setPen(QColor("#4CAF50"));
        painter->drawText(QRect(card.right() - 62, footerY, 50, 18),
                          Qt::AlignRight | Qt::AlignVCenter, QStringLiteral("● 可用"));

        painter->restore();
    }

    QSize sizeHint(const QStyleOptionViewItem &option, const QModelIndex &) const override
    {
        return QSize(qMax(280, option.rect.width()), 256);
    }

private:
    static void drawCube(QPainter *painter, const QPoint &center, int radius)
    {
        const QPoint top(center.x(), center.y() - radius);
        const QPoint upperRight(center.x() + radius, center.y() - radius / 2);
        const QPoint lowerRight(center.x() + radius, center.y() + radius / 2);
        const QPoint bottom(center.x(), center.y() + radius);
        const QPoint lowerLeft(center.x() - radius, center.y() + radius / 2);
        const QPoint upperLeft(center.x() - radius, center.y() - radius / 2);
        QPolygon polygon;
        polygon << top << upperRight << lowerRight << bottom << lowerLeft << upperLeft;
        painter->setBrush(QColor("#2b2b2b"));
        painter->setPen(QPen(QColor("#666666"), 2));
        painter->drawPolygon(polygon);
        painter->drawLine(top, bottom);
        painter->drawLine(upperLeft, lowerRight);
        painter->drawLine(upperRight, lowerLeft);
    }
};

} // namespace

WorkpieceCardView::WorkpieceCardView(QWidget *parent)
    : QListView(parent)
{
    setViewMode(QListView::IconMode);
    setFlow(QListView::LeftToRight);
    setWrapping(true);
    setResizeMode(QListView::Adjust);
    setMovement(QListView::Static);
    setSelectionMode(QAbstractItemView::SingleSelection);
    setSelectionBehavior(QAbstractItemView::SelectItems);
    setVerticalScrollMode(QAbstractItemView::ScrollPerPixel);
    setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    setMouseTracking(true);
    setSpacing(0);
    setUniformItemSizes(true);
    setItemDelegate(new WorkpieceCardDelegate(this));
}

void WorkpieceCardView::resizeEvent(QResizeEvent *event)
{
    QListView::resizeEvent(event);
    updateGridSize();
}

void WorkpieceCardView::updateGridSize()
{
    const int availableWidth = qMax(1, viewport()->width());
    const int scrollBarReserve = style()->pixelMetric(QStyle::PM_ScrollBarExtent) + 2;
    const int usableWidth = qMax(1, availableWidth - scrollBarReserve);
    const int columns = qMax(1, usableWidth / 300);
    const int cellWidth = qMax(280, usableWidth / columns);
    const QSize nextSize(cellWidth, 256);
    if (gridSize() != nextSize) setGridSize(nextSize);
}

} // namespace newvisi
