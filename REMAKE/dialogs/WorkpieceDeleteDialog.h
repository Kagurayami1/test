#ifndef NEWVISI_WORKPIECEDELETEDIALOG_H
#define NEWVISI_WORKPIECEDELETEDIALOG_H

#include <QDialog>

class QLabel;

namespace newvisi {

class WorkpieceDeleteDialog : public QDialog
{
    Q_OBJECT

public:
    explicit WorkpieceDeleteDialog(QWidget *parent = nullptr);

    void setWorkpieceName(const QString &name);

private:
    QLabel *m_confirmationLabel = nullptr;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEDELETEDIALOG_H
