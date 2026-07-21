#ifndef NEWVISI_WORKPIECERENAMEDIALOG_H
#define NEWVISI_WORKPIECERENAMEDIALOG_H

#include <QDialog>

class QLineEdit;

namespace newvisi {

class WorkpieceRenameDialog : public QDialog
{
    Q_OBJECT

public:
    explicit WorkpieceRenameDialog(QWidget *parent = nullptr);

    void setCurrentName(const QString &name);
    QString requestedName() const;

private:
    QLineEdit *m_nameEdit = nullptr;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECERENAMEDIALOG_H
