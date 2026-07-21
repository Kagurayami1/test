#include "shell/MainToolBar.h"

#include <QFrame>
#include <QPainter>
#include <QPixmap>
#include <QSignalBlocker>
#include <QToolButton>

namespace newvisi {

MainToolBar::MainToolBar(QWidget *parent)
    : QFrame(parent)
{
}

void MainToolBar::initialize()
{
    if (m_initialized) {
        return;
    }
    m_initialized = true;

    bindPageAction(QStringLiteral("taskExecutionAction"), QStringLiteral("task-exec"));
    bindPageAction(QStringLiteral("workpieceManagerAction"), QStringLiteral("workpiece-mgr"));
    bindPageAction(QStringLiteral("deviceManagementAction"), QStringLiteral("device-mgr"));
    bindPageAction(QStringLiteral("productionReportAction"), QStringLiteral("report"));

    m_globalParamsAction = findChild<QToolButton *>(QStringLiteral("globalParamsAction"));
    if (m_globalParamsAction) {
        m_globalParamsAction->setCheckable(true);
        m_sourceIcons.insert(m_globalParamsAction, m_globalParamsAction->icon());
        connect(m_globalParamsAction, &QToolButton::clicked, this, [this] {
            setCurrentPageKey(m_currentPageKey);
            emit globalParamsMenuRequested();
        });
    }

    const auto actions = findChildren<QToolButton *>();
    for (QToolButton *action : actions) {
        action->setFixedSize(56, 50);
        if (!m_sourceIcons.contains(action)) {
            m_sourceIcons.insert(action, action->icon());
        }
        updateActionAppearance(action, false, QColor(QStringLiteral("#094771")));
    }

    for (const QString &separatorName : {QStringLiteral("toolbarSeparator1"),
                                         QStringLiteral("toolbarSeparator2"),
                                         QStringLiteral("toolbarSeparator3"),
                                         QStringLiteral("toolbarSeparator4")}) {
        if (auto *separator = findChild<QFrame *>(separatorName)) {
            separator->setFrameShape(QFrame::NoFrame);
            separator->setFixedWidth(1);
        }
    }

    m_servoStatusAction = findChild<QToolButton *>(QStringLiteral("servoStatusAction"));
    if (m_servoStatusAction) {
        updateActionAppearance(m_servoStatusAction, true, QColor(QStringLiteral("#4CAF50")));
    }
}

void MainToolBar::bindPageAction(const QString &objectName, const QString &pageKey)
{
    auto *button = findChild<QToolButton *>(objectName);
    if (!button) {
        return;
    }
    button->setCheckable(true);
    m_sourceIcons.insert(button, button->icon());
    m_pageKeys.insert(button, pageKey);
    connect(button, &QToolButton::clicked, this, [this, pageKey] {
        emit pageRequested(pageKey);
        setCurrentPageKey(m_currentPageKey);
    });
}

void MainToolBar::setCurrentPageKey(const QString &pageKey)
{
    m_currentPageKey = pageKey;
    for (auto iterator = m_pageKeys.cbegin(); iterator != m_pageKeys.cend(); ++iterator) {
        QToolButton *button = iterator.key();
        const bool active = iterator.value() == pageKey;
        const QSignalBlocker blocker(button);
        button->setChecked(active);
        const QColor activeColor = iterator.value() == QStringLiteral("workpiece-mgr")
            ? QColor(QStringLiteral("#4CAF50"))
            : QColor(QStringLiteral("#094771"));
        updateActionAppearance(button, active, activeColor);
    }

    if (m_globalParamsAction) {
        const bool active = pageKey.startsWith(QStringLiteral("global-params-"));
        const QSignalBlocker blocker(m_globalParamsAction);
        m_globalParamsAction->setChecked(active);
        updateActionAppearance(m_globalParamsAction, active, QColor(QStringLiteral("#094771")));
    }
    if (m_servoStatusAction) {
        updateActionAppearance(m_servoStatusAction, true, QColor(QStringLiteral("#4CAF50")));
    }
}

QToolButton *MainToolBar::globalParamsAction() const noexcept
{
    return m_globalParamsAction;
}

void MainToolBar::updateActionAppearance(QToolButton *button, bool active,
                                         const QColor &activeColor)
{
    if (!button || !m_sourceIcons.contains(button)) {
        return;
    }
    const QColor color = active ? activeColor : QColor(QStringLiteral("#d4d4d4"));
    button->setIcon(tintedIcon(m_sourceIcons.value(button), button->iconSize(), color));
}

QIcon MainToolBar::tintedIcon(const QIcon &source, const QSize &size, const QColor &color)
{
    if (source.isNull() || !size.isValid()) {
        return source;
    }
    QPixmap sourcePixmap = source.pixmap(size);
    QPixmap tinted(size);
    tinted.fill(Qt::transparent);

    QPainter painter(&tinted);
    painter.drawPixmap(0, 0, sourcePixmap);
    painter.setCompositionMode(QPainter::CompositionMode_SourceIn);
    painter.fillRect(tinted.rect(), color);
    painter.end();
    return QIcon(tinted);
}

} // namespace newvisi
