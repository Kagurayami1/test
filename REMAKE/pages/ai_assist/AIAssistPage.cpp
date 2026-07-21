#include "pages/ai_assist/AIAssistPage.h"
#include "ui_AIAssistPage.h"

#include <QToolButton>

namespace newvisi {

AIAssistPage::AIAssistPage(QWidget *parent)
    : QWidget(parent), ui(new Ui::AIAssistPage)
{
    ui->setupUi(this);
    setAttribute(Qt::WA_StyledBackground, true);
    connect(ui->closeButton, &QToolButton::clicked,
            this, &AIAssistPage::closeRequested);
}

AIAssistPage::~AIAssistPage()
{
    delete ui;
}

} // namespace newvisi
