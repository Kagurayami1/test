#ifndef NEWVISI_PRODUCTIONREPORTPAGE_H
#define NEWVISI_PRODUCTIONREPORTPAGE_H

#include "shell/IPageLifecycle.h"

#include <QWidget>

namespace Ui { class ProductionReportPage; }

namespace newvisi {

class ProductionReportPage : public QWidget, public IPageLifecycle
{
    Q_OBJECT

public:
    explicit ProductionReportPage(QWidget *parent = nullptr);
    ~ProductionReportPage() override;
    OperationResult onPageActivated() override;
    void onPageDeactivated() override;

private:
    Ui::ProductionReportPage *ui;
};

} // namespace newvisi

#endif // NEWVISI_PRODUCTIONREPORTPAGE_H
