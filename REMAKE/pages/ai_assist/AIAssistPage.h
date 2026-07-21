#ifndef NEWVISI_AIASSISTPAGE_H
#define NEWVISI_AIASSISTPAGE_H

#include <QWidget>

namespace Ui { class AIAssistPage; }

namespace newvisi {

class AIAssistPage final : public QWidget
{
    Q_OBJECT

public:
    explicit AIAssistPage(QWidget *parent = nullptr);
    ~AIAssistPage() override;

signals:
    void closeRequested();

private:
    Ui::AIAssistPage *ui;
};

} // namespace newvisi

#endif // NEWVISI_AIASSISTPAGE_H
