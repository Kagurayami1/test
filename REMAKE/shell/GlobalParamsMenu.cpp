#include "shell/GlobalParamsMenu.h"

#include <QKeyEvent>
#include <QSignalBlocker>
#include <QToolButton>

namespace newvisi {

GlobalParamsMenu::GlobalParamsMenu(QWidget *parent)
    : QFrame(parent)
{
}

void GlobalParamsMenu::initialize()
{
    if (m_initialized) {
        return;
    }
    m_initialized = true;

    bindAction(QStringLiteral("globalParamsCalibrationAction"),
               QStringLiteral("global-params-calibration"));
    bindAction(QStringLiteral("globalParamsWeldingAction"),
               QStringLiteral("global-params-welding"));
    bindAction(QStringLiteral("globalParamsSystemAction"),
               QStringLiteral("global-params-system"));
    bindAction(QStringLiteral("globalParamsWorkpieceAction"),
               QStringLiteral("global-params-workpiece"));
    bindAction(QStringLiteral("globalParamsSecurityAction"),
               QStringLiteral("global-params-security"));

    setWindowFlags(Qt::Popup | Qt::FramelessWindowHint);
    setAttribute(Qt::WA_DeleteOnClose, false);
    setFixedSize(120, 184);
    hide();
}

void GlobalParamsMenu::toggleAt(QWidget *toolbar, QWidget *anchor)
{
    if (isVisible()) {
        hide();
        return;
    }
    if (!toolbar || !anchor) {
        return;
    }

    const QPoint anchorInToolbar = anchor->mapTo(toolbar, QPoint(0, 0));
    move(toolbar->mapToGlobal(QPoint(anchorInToolbar.x() - 8, toolbar->height() - 2)));
    show();
    raise();
    activateWindow();
    setFocus(Qt::PopupFocusReason);
}

void GlobalParamsMenu::setCurrentPageKey(const QString &pageKey)
{
    for (auto iterator = m_actions.cbegin(); iterator != m_actions.cend(); ++iterator) {
        const QSignalBlocker blocker(iterator.value());
        iterator.value()->setChecked(iterator.key() == pageKey);
    }
}

void GlobalParamsMenu::keyPressEvent(QKeyEvent *event)
{
    if (event->key() == Qt::Key_Escape) {
        hide();
        event->accept();
        return;
    }
    QFrame::keyPressEvent(event);
}

void GlobalParamsMenu::bindAction(const QString &objectName, const QString &pageKey)
{
    auto *button = findChild<QToolButton *>(objectName);
    if (!button) {
        return;
    }
    button->setCheckable(true);
    m_actions.insert(pageKey, button);
    connect(button, &QToolButton::clicked, this, [this, pageKey] {
        hide();
        emit pageRequested(pageKey);
    });
}

} // namespace newvisi
