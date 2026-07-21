#ifndef NEWVISI_GLOBALPARAMSMENU_H
#define NEWVISI_GLOBALPARAMSMENU_H

#include <QFrame>
#include <QHash>

class QKeyEvent;
class QToolButton;

namespace newvisi {

class GlobalParamsMenu : public QFrame
{
    Q_OBJECT

public:
    explicit GlobalParamsMenu(QWidget *parent = nullptr);

    void initialize();
    void toggleAt(QWidget *toolbar, QWidget *anchor);
    void setCurrentPageKey(const QString &pageKey);

signals:
    void pageRequested(const QString &pageKey);

protected:
    void keyPressEvent(QKeyEvent *event) override;

private:
    void bindAction(const QString &objectName, const QString &pageKey);

    QHash<QString, QToolButton *> m_actions;
    bool m_initialized = false;
};

} // namespace newvisi

#endif // NEWVISI_GLOBALPARAMSMENU_H
