#include "shell/WindowChromeController.h"

#include "shell/TitleBar.h"

#include <QEvent>
#include <QIcon>
#include <QMainWindow>
#include <QToolButton>
#include <QWindow>

namespace newvisi {

WindowChromeController::WindowChromeController(QMainWindow &window, TitleBar &titleBar,
                                               QToolButton *minimizeButton,
                                               QToolButton *maximizeButton,
                                               QToolButton *closeButton)
    : QObject(&window)
    , m_window(window)
    , m_maximizeButton(maximizeButton)
{
    m_window.setWindowFlag(Qt::FramelessWindowHint, true);
    m_window.setMinimumSize(1180, 720);
    m_window.resize(1280, 720);

    connect(&titleBar, &TitleBar::dragRequested,
            this, &WindowChromeController::beginSystemMove);
    connect(&titleBar, &TitleBar::maximizeRequested,
            this, &WindowChromeController::toggleMaximized);
    if (minimizeButton) {
        connect(minimizeButton, &QToolButton::clicked, &m_window, &QMainWindow::showMinimized);
    }
    if (maximizeButton) {
        connect(maximizeButton, &QToolButton::clicked,
                this, &WindowChromeController::toggleMaximized);
    }
    if (closeButton) {
        connect(closeButton, &QToolButton::clicked, &m_window, &QMainWindow::close);
    }
    m_window.installEventFilter(this);
    updateMaximizePresentation();
}

void WindowChromeController::beginSystemMove()
{
    if (QWindow *handle = m_window.windowHandle()) {
        handle->startSystemMove();
    }
}

void WindowChromeController::toggleMaximized()
{
    if (m_window.isMaximized()) {
        m_window.showNormal();
    } else {
        m_window.showMaximized();
    }
    updateMaximizePresentation();
}

bool WindowChromeController::eventFilter(QObject *watched, QEvent *event)
{
    if (watched == &m_window && event->type() == QEvent::WindowStateChange) {
        updateMaximizePresentation();
    }
    return QObject::eventFilter(watched, event);
}

void WindowChromeController::updateMaximizePresentation()
{
    const bool maximized = m_window.isMaximized();
    if (m_maximizeButton) {
        m_maximizeButton->setIcon(QIcon(maximized
            ? QStringLiteral(":/resources/icons/window_restore.svg")
            : QStringLiteral(":/resources/icons/window_maximize.svg")));
        m_maximizeButton->setToolTip(maximized ? QStringLiteral("还原")
                                               : QStringLiteral("最大化"));
    }
    if (m_lastMaximized != maximized) {
        m_lastMaximized = maximized;
        emit maximizedChanged(maximized);
    }
}

} // namespace newvisi
