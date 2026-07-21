#ifndef NEWVISI_AIASSISTDIALOG_H
#define NEWVISI_AIASSISTDIALOG_H

#include <QDialog>

namespace newvisi {

class AIAssistDialog final : public QDialog
{
    Q_OBJECT

public:
    explicit AIAssistDialog(QWidget *parent = nullptr);
};

} // namespace newvisi

#endif // NEWVISI_AIASSISTDIALOG_H
