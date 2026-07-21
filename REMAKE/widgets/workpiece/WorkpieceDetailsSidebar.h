#ifndef NEWVISI_WORKPIECEDETAILSSIDEBAR_H
#define NEWVISI_WORKPIECEDETAILSSIDEBAR_H

#include "models/WorkpieceData.h"

#include <QFrame>

namespace Ui { class WorkpieceDetailsSidebar; }

namespace newvisi {

class WorkpieceDetailsSidebar : public QFrame
{
    Q_OBJECT

public:
    explicit WorkpieceDetailsSidebar(QWidget *parent = nullptr);
    ~WorkpieceDetailsSidebar() override;

    void setState(const WorkpieceDetailsState &state);
    void setLargePreviewToolTip(const QString &toolTip);
    const WorkpieceDetailsState &state() const noexcept { return m_state; }

signals:
    void closeRequested();
    void renameRequested();
    void deleteRequested();
    void largePreviewRequested();

protected:
    void resizeEvent(QResizeEvent *event) override;

private:
    void updatePreview();
    void updateActionState();

    Ui::WorkpieceDetailsSidebar *ui;
    WorkpieceDetailsState m_state;
    QString m_largePreviewToolTip;
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECEDETAILSSIDEBAR_H
