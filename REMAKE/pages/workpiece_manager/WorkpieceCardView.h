#ifndef NEWVISI_WORKPIECECARDVIEW_H
#define NEWVISI_WORKPIECECARDVIEW_H

#include <QListView>

namespace newvisi {

class WorkpieceCardView : public QListView
{
    Q_OBJECT

public:
    explicit WorkpieceCardView(QWidget *parent = nullptr);

protected:
    void resizeEvent(QResizeEvent *event) override;

private:
    void updateGridSize();
};

} // namespace newvisi

#endif // NEWVISI_WORKPIECECARDVIEW_H
