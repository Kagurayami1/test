#ifndef NEWVISI_TITLEBAR_H
#define NEWVISI_TITLEBAR_H

#include <QFrame>

class QMouseEvent;
class QResizeEvent;

namespace newvisi {

class AppStatusModel;

class TitleBar : public QFrame
{
    Q_OBJECT

public:
    explicit TitleBar(QWidget *parent = nullptr);

    void initialize(AppStatusModel &model);

signals:
    void dragRequested();
    void maximizeRequested();
    void aiAssistRequested();

protected:
    void mousePressEvent(QMouseEvent *event) override;
    void mouseDoubleClickEvent(QMouseEvent *event) override;
    void resizeEvent(QResizeEvent *event) override;

private:
    void positionCenteredTitle();
    bool m_initialized = false;
};

} // namespace newvisi

#endif // NEWVISI_TITLEBAR_H
