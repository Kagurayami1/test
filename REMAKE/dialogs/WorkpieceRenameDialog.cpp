#include "dialogs/WorkpieceRenameDialog.h"

#include <QDialogButtonBox>
#include <QLineEdit>
#include <QVBoxLayout>

namespace newvisi {

WorkpieceRenameDialog::WorkpieceRenameDialog(QWidget *parent)
    : QDialog(parent)
    , m_nameEdit(new QLineEdit(this))
{
    setObjectName(QStringLiteral("renameDialog"));
    setWindowTitle(QStringLiteral("重命名工件"));
    resize(320, 110);
    m_nameEdit->setObjectName(QStringLiteral("renameField"));
    m_nameEdit->setPlaceholderText(QStringLiteral("请输入工件名称"));
    auto *buttons = new QDialogButtonBox(
        QDialogButtonBox::Ok | QDialogButtonBox::Cancel, Qt::Horizontal, this);
    buttons->setObjectName(QStringLiteral("renameDialogButtonBox"));
    auto *layout = new QVBoxLayout(this);
    layout->addWidget(m_nameEdit);
    layout->addWidget(buttons);
    connect(buttons, &QDialogButtonBox::accepted, this, &QDialog::accept);
    connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
}

void WorkpieceRenameDialog::setCurrentName(const QString &name)
{
    m_nameEdit->setText(name);
}

QString WorkpieceRenameDialog::requestedName() const
{
    return m_nameEdit->text();
}

} // namespace newvisi
