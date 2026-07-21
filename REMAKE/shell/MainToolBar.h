#ifndef NEWVISI_MAINTOOLBAR_H
#define NEWVISI_MAINTOOLBAR_H

#include <QFrame>
#include <QHash>
#include <QIcon>
#include <QString>

class QToolButton;

namespace newvisi {

class MainToolBar : public QFrame
{
    Q_OBJECT

public:
    explicit MainToolBar(QWidget *parent = nullptr);

    void initialize();
    void setCurrentPageKey(const QString &pageKey);
    QToolButton *globalParamsAction() const noexcept;

signals:
    void pageRequested(const QString &pageKey);
    void globalParamsMenuRequested();

private:
    void bindPageAction(const QString &objectName, const QString &pageKey);
    void updateActionAppearance(QToolButton *button, bool active, const QColor &activeColor);
    static QIcon tintedIcon(const QIcon &source, const QSize &size, const QColor &color);

    QHash<QToolButton *, QIcon> m_sourceIcons;
    QHash<QToolButton *, QString> m_pageKeys;
    QToolButton *m_globalParamsAction = nullptr;
    QToolButton *m_servoStatusAction = nullptr;
    QString m_currentPageKey;
    bool m_initialized = false;
};

} // namespace newvisi

#endif // NEWVISI_MAINTOOLBAR_H
