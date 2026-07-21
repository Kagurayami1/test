#ifndef NEWVISI_GLOBALPARAMSPAGE_H
#define NEWVISI_GLOBALPARAMSPAGE_H

#include "shell/IPageLifecycle.h"

#include <QWidget>

namespace Ui { class GlobalParamsPage; }

namespace newvisi {

class GlobalParamsPage : public QWidget, public IPageLifecycle
{
    Q_OBJECT

public:
    explicit GlobalParamsPage(QWidget *parent = nullptr);
    ~GlobalParamsPage() override;
    OperationResult onPageActivated() override;
    void onPageDeactivated() override;
    OperationResult setPageKey(const QString &pageKey);
    QString currentPageKey() const { return m_currentPageKey; }

private:
    Ui::GlobalParamsPage *ui;
    QString m_currentPageKey = QStringLiteral("global-params-welding");
};

} // namespace newvisi

#endif // NEWVISI_GLOBALPARAMSPAGE_H
