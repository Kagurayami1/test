#include "pages/device_management/DeviceManagementPage.h"
#include "ui_DeviceManagementPage.h"

namespace newvisi {

DeviceManagementPage::DeviceManagementPage(QWidget *parent)
    : QWidget(parent), ui(new Ui::DeviceManagementPage)
{
    ui->setupUi(this);
}

DeviceManagementPage::~DeviceManagementPage() { delete ui; }
OperationResult DeviceManagementPage::onPageActivated() { return OperationResult::success(); }
void DeviceManagementPage::onPageDeactivated() {}

} // namespace newvisi
