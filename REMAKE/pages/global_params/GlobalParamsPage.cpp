#include "pages/global_params/GlobalParamsPage.h"
#include "ui_GlobalParamsPage.h"

#include <QHash>

namespace newvisi {

GlobalParamsPage::GlobalParamsPage(QWidget *parent)
    : QWidget(parent), ui(new Ui::GlobalParamsPage)
{
    ui->setupUi(this);
}

GlobalParamsPage::~GlobalParamsPage() { delete ui; }
OperationResult GlobalParamsPage::onPageActivated() { return setPageKey(m_currentPageKey); }
void GlobalParamsPage::onPageDeactivated() {}

OperationResult GlobalParamsPage::setPageKey(const QString &pageKey)
{
    static const QHash<QString, QString> titles = {
        {QStringLiteral("global-params-calibration"), QStringLiteral("标定参数")},
        {QStringLiteral("global-params-welding"), QStringLiteral("焊接参数")},
        {QStringLiteral("global-params-system"), QStringLiteral("系统参数")},
        {QStringLiteral("global-params-workpiece"), QStringLiteral("工件参数")},
        {QStringLiteral("global-params-security"), QStringLiteral("安全参数")},
    };
    if (!titles.contains(pageKey)) {
        return OperationResult::failure(ErrorCode::NotRegistered,
                                        QStringLiteral("全局参数页面键未注册：%1").arg(pageKey));
    }

    m_currentPageKey = pageKey;
    if (pageKey == QStringLiteral("global-params-welding")) {
        ui->globalParamsStackedWidget->setCurrentWidget(ui->weldingParamsPage);
    } else {
        ui->placeholderPageTitleLabel->setText(titles.value(pageKey));
        ui->placeholderPageMessageLabel->setText(QStringLiteral("页面开发中，暂时占位"));
        ui->globalParamsStackedWidget->setCurrentWidget(ui->globalParamsPlaceholderPage);
    }
    return OperationResult::success();
}

} // namespace newvisi
