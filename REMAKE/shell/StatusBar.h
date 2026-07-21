#ifndef NEWVISI_STATUSBAR_H
#define NEWVISI_STATUSBAR_H

#include <QFrame>
#include <QPointer>

namespace newvisi {

class AppStatusModel;

class StatusBar : public QFrame
{
    Q_OBJECT

public:
    explicit StatusBar(QWidget *parent = nullptr);

    void initialize(AppStatusModel &model);

private:
    void refreshLatestStatus();
    void refreshTelemetry();

    QPointer<AppStatusModel> m_model;
};

} // namespace newvisi

#endif // NEWVISI_STATUSBAR_H
