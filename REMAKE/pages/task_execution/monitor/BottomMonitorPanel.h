#ifndef NEWVISI_BOTTOMMONITORPANEL_H
#define NEWVISI_BOTTOMMONITORPANEL_H

#include <QWidget>

#include <memory>

namespace Ui { class BottomMonitorPanel; }

class QSortFilterProxyModel;
class QTimer;

namespace newvisi {

class AlarmModel;
class AppLogService;
class IoStateModel;
class LogModel;
class RuntimeEventStore;

class BottomMonitorPanel final : public QWidget
{
    Q_OBJECT

public:
    explicit BottomMonitorPanel(QWidget *parent = nullptr);
    BottomMonitorPanel(AppLogService &logService,
                       QWidget *parent);
    BottomMonitorPanel(AppLogService &logService,
                       RuntimeEventStore &eventStore,
                       QWidget *parent = nullptr);
    ~BottomMonitorPanel() override;

    void activate();
    void deactivate();
    void refreshNow();

    bool isRefreshActive() const;
    int refreshCount() const noexcept { return m_refreshCount; }
    int currentTab() const;
    LogModel &logModel() noexcept;
    AlarmModel &alarmModel() noexcept;
    IoStateModel &ioStateModel() noexcept;
    AppLogService &logService() noexcept;

protected:
    bool eventFilter(QObject *watched, QEvent *event) override;

private:
    void initialize(AppLogService &logService, RuntimeEventStore &eventStore);
    void syncIoGridGeometry();
    void updateEmptyStates();
    void updateIoPresentation();

    Ui::BottomMonitorPanel *ui;
    AppLogService *m_logService = nullptr;
    RuntimeEventStore *m_eventStore = nullptr;
    AppLogService *m_ownedLogService = nullptr;
    std::unique_ptr<RuntimeEventStore> m_ownedEventStore;
    LogModel *m_logModel = nullptr;
    AlarmModel *m_alarmModel = nullptr;
    IoStateModel *m_ioStateModel = nullptr;
    QSortFilterProxyModel *m_inputProxy = nullptr;
    QSortFilterProxyModel *m_outputProxy = nullptr;
    QTimer *m_refreshTimer = nullptr;
    int m_refreshCount = 0;
};

} // namespace newvisi

#endif // NEWVISI_BOTTOMMONITORPANEL_H
