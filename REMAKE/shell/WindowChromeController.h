#ifndef NEWVISI_WINDOWCHROMECONTROLLER_H
#define NEWVISI_WINDOWCHROMECONTROLLER_H

#include <QObject>

class QMainWindow;
class QToolButton;
class QEvent;

namespace newvisi {

class TitleBar;

class WindowChromeController : public QObject
{
    Q_OBJECT

public:
    WindowChromeController(QMainWindow &window, TitleBar &titleBar,
                           QToolButton *minimizeButton, QToolButton *maximizeButton,
                           QToolButton *closeButton);

public slots:
    void beginSystemMove();
    void toggleMaximized();

signals:
    void maximizedChanged(bool maximized);

protected:
    bool eventFilter(QObject *watched, QEvent *event) override;

private:
    void updateMaximizePresentation();

    QMainWindow &m_window;
    QToolButton *m_maximizeButton = nullptr;
    bool m_lastMaximized = false;
};

} // namespace newvisi

#endif // NEWVISI_WINDOWCHROMECONTROLLER_H
