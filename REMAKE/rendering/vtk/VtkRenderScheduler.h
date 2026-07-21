#ifndef NEWVISI_VTKRENDERSCHEDULER_H
#define NEWVISI_VTKRENDERSCHEDULER_H

#include <QObject>

namespace newvisi {

class VtkRenderScheduler final : public QObject
{
    Q_OBJECT

public:
    explicit VtkRenderScheduler(QObject *parent = nullptr);

    void requestRender();
    void stop();
    bool isPending() const noexcept { return m_pending; }
    bool isStopped() const noexcept { return m_stopped; }

signals:
    void renderDue();

private:
    bool m_pending = false;
    bool m_stopped = false;
};

} // namespace newvisi

#endif // NEWVISI_VTKRENDERSCHEDULER_H
