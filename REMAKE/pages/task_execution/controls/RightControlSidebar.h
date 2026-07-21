#ifndef NEWVISI_RIGHTCONTROLSIDEBAR_H
#define NEWVISI_RIGHTCONTROLSIDEBAR_H

#include <QHash>
#include <QWidget>

namespace Ui { class RightControlSidebar; }

class QAbstractButton;
class QToolButton;

namespace newvisi {

class SimulationController;
class TaskExecutionController;

class RightControlSidebar : public QWidget
{
    Q_OBJECT

public:
    RightControlSidebar(TaskExecutionController &controller,
                        SimulationController &simulation,
                        QWidget *parent = nullptr);
    ~RightControlSidebar() override;

    QList<QToolButton *> sectionHeaders() const;
    bool isSectionExpanded(const QString &headerObjectName) const;

protected:
    bool event(QEvent *event) override;
    bool eventFilter(QObject *watched, QEvent *event) override;

private:
    void connectSection(QToolButton *header, QWidget *body);
    void connectJogButton(QAbstractButton *button, const QString &axis, int direction);
    void updatePresentation();
    void updateConfiguration();
    QVector<double> jointTargets() const;

    Ui::RightControlSidebar *ui;
    TaskExecutionController &m_controller;
    SimulationController &m_simulation;
    QHash<QToolButton *, QWidget *> m_sections;
    QList<QAbstractButton *> m_jogButtons;
};

} // namespace newvisi

#endif // NEWVISI_RIGHTCONTROLSIDEBAR_H
