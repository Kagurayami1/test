#include "shell/TitleBar.h"

#include "models/AppStatusModel.h"
#include "shell/AIAssistButton.h"

#include <QLabel>
#include <QGridLayout>
#include <QMouseEvent>
#include <QPixmap>
#include <QResizeEvent>

namespace newvisi {

TitleBar::TitleBar(QWidget *parent)
    : QFrame(parent)
{
}

void TitleBar::initialize(AppStatusModel &model)
{
    if (m_initialized) {
        return;
    }
    m_initialized = true;

    if (auto *grid = qobject_cast<QGridLayout *>(layout())) {
        grid->setColumnStretch(0, 1);
        grid->setColumnStretch(1, 0);
        grid->setColumnStretch(2, 1);
        if (auto *title = findChild<QLabel *>(QStringLiteral("appNameLabel"))) {
            grid->removeWidget(title);
            title->setAttribute(Qt::WA_TransparentForMouseEvents);
            title->raise();
        }
    }

    if (auto *logo = findChild<QLabel *>(QStringLiteral("appLogoLabel"))) {
        const QPixmap source(QStringLiteral(":/resources/icons/logo_app.png"));
        logo->setPixmap(source.scaledToHeight(18, Qt::SmoothTransformation));
        logo->setAlignment(Qt::AlignLeft | Qt::AlignVCenter);
    }

    if (auto *clock = findChild<QLabel *>(QStringLiteral("currentTimeLabel"))) {
        clock->setText(model.currentTimeText());
        connect(&model, &AppStatusModel::clockChanged, clock, [&model, clock] {
            clock->setText(model.currentTimeText());
        });
    }
    if (auto *aiAssist = findChild<AIAssistButton *>(QStringLiteral("aiAssistButton"))) {
        connect(aiAssist, &QAbstractButton::clicked,
                this, &TitleBar::aiAssistRequested);
    }
    positionCenteredTitle();
}

void TitleBar::mousePressEvent(QMouseEvent *event)
{
    if (event->button() == Qt::LeftButton) {
        emit dragRequested();
        event->accept();
        return;
    }
    QFrame::mousePressEvent(event);
}

void TitleBar::mouseDoubleClickEvent(QMouseEvent *event)
{
    if (event->button() == Qt::LeftButton) {
        emit maximizeRequested();
        event->accept();
        return;
    }
    QFrame::mouseDoubleClickEvent(event);
}

void TitleBar::resizeEvent(QResizeEvent *event)
{
    QFrame::resizeEvent(event);
    positionCenteredTitle();
}

void TitleBar::positionCenteredTitle()
{
    auto *title = findChild<QLabel *>(QStringLiteral("appNameLabel"));
    if (!title) return;
    const int titleWidth = title->sizeHint().width();
    title->setGeometry((width() - titleWidth) / 2, 0, titleWidth, height());
}

} // namespace newvisi
