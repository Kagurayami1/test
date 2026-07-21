#include "rendering/vtk/VtkRenderScheduler.h"

#include <QMetaObject>
#include <QPointer>
#include <QThread>

namespace newvisi {

VtkRenderScheduler::VtkRenderScheduler(QObject *parent)
    : QObject(parent)
{
}

void VtkRenderScheduler::requestRender()
{
    if (thread() != QThread::currentThread()) {
        QMetaObject::invokeMethod(this, &VtkRenderScheduler::requestRender,
                                  Qt::QueuedConnection);
        return;
    }
    if (m_stopped || m_pending) return;

    m_pending = true;
    const QPointer<VtkRenderScheduler> guarded(this);
    QMetaObject::invokeMethod(this, [guarded] {
        if (!guarded) return;
        guarded->m_pending = false;
        if (!guarded->m_stopped) emit guarded->renderDue();
    }, Qt::QueuedConnection);
}

void VtkRenderScheduler::stop()
{
    if (thread() != QThread::currentThread()) {
        QMetaObject::invokeMethod(this, &VtkRenderScheduler::stop,
                                  Qt::QueuedConnection);
        return;
    }
    m_stopped = true;
    m_pending = false;
}

} // namespace newvisi
