#include "dialogs/WorkpieceDeleteDialog.h"

#include <QDialogButtonBox>
#include <QLabel>
#include <QVBoxLayout>

namespace newvisi {

WorkpieceDeleteDialog::WorkpieceDeleteDialog(QWidget *parent)
    : QDialog(parent)
    , m_confirmationLabel(new QLabel(this))
{
    setObjectName(QStringLiteral("deleteDialog"));
    setWindowTitle(QStringLiteral("删除工件"));
    resize(340, 130);
    m_confirmationLabel->setObjectName(QStringLiteral("deleteConfirmationLabel"));
    m_confirmationLabel->setWordWrap(true);
    auto *buttons = new QDialogButtonBox(
        QDialogButtonBox::Yes | QDialogButtonBox::No, Qt::Horizontal, this);
    buttons->setObjectName(QStringLiteral("deleteDialogButtonBox"));
    auto *layout = new QVBoxLayout(this);
    layout->addWidget(m_confirmationLabel);
    layout->addWidget(buttons);
    connect(buttons, &QDialogButtonBox::accepted, this, &QDialog::accept);
    connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
}

void WorkpieceDeleteDialog::setWorkpieceName(const QString &name)
{
    m_confirmationLabel->setText(
        QStringLiteral("确定删除“%1”？关联焊缝 JSON 也会一并删除。").arg(name));
}

} // namespace newvisi
