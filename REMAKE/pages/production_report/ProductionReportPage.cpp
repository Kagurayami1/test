#include "pages/production_report/ProductionReportPage.h"
#include "ui_ProductionReportPage.h"

namespace newvisi {

ProductionReportPage::ProductionReportPage(QWidget *parent)
    : QWidget(parent), ui(new Ui::ProductionReportPage)
{
    ui->setupUi(this);
}

ProductionReportPage::~ProductionReportPage() { delete ui; }
OperationResult ProductionReportPage::onPageActivated() { return OperationResult::success(); }
void ProductionReportPage::onPageDeactivated() {}

} // namespace newvisi
