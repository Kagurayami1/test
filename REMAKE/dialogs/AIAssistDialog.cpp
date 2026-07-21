#include "dialogs/AIAssistDialog.h"
#include "pages/ai_assist/AIAssistPage.h"

#include <QVBoxLayout>

namespace newvisi {

AIAssistDialog::AIAssistDialog(QWidget *parent)
    : QDialog(parent)
{
    setObjectName(QStringLiteral("aiAssistDialog"));
    setWindowTitle(QStringLiteral("AI辅助"));
    setWindowModality(Qt::NonModal);
    setWindowFlags(Qt::Dialog | Qt::FramelessWindowHint);
    setAttribute(Qt::WA_DeleteOnClose);
    setAttribute(Qt::WA_StyledBackground, true);
    setMinimumSize(430, 620);
    resize(557, 937);
    setStyleSheet(QStringLiteral(
        "QDialog#aiAssistDialog { background-color: #18191b; border: 1px solid #2e3033; }"));

    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(0, 0, 0, 0);
    auto *page = new AIAssistPage(this);
    connect(page, &AIAssistPage::closeRequested, this, &QDialog::close);
    layout->addWidget(page);
}

} // namespace newvisi
