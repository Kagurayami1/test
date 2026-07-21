#ifndef NEWVISI_DEVICEMANAGEMENTPAGE_H
#define NEWVISI_DEVICEMANAGEMENTPAGE_H

#include "shell/IPageLifecycle.h"

#include <QWidget>

namespace Ui { class DeviceManagementPage; }

namespace newvisi {

class DeviceManagementPage : public QWidget, public IPageLifecycle
{
    Q_OBJECT

public:
    explicit DeviceManagementPage(QWidget *parent = nullptr);
    ~DeviceManagementPage() override;
    OperationResult onPageActivated() override;
    void onPageDeactivated() override;

private:
    Ui::DeviceManagementPage *ui;
};

} // namespace newvisi

#endif // NEWVISI_DEVICEMANAGEMENTPAGE_H
