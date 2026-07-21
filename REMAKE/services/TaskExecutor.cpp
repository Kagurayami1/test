#include "services/TaskExecutor.h"

#include <QMetaObject>
#include <QPointer>
#include <QRunnable>
#include <QThread>

#include <exception>
#include <utility>

namespace newvisi {

TaskHandle::TaskHandle(QString name, QObject *parent)
    : QObject(parent)
    , m_name(std::move(name))
    , m_cancelled(std::make_shared<std::atomic_bool>(false))
{
}

bool TaskHandle::isFinished() const
{
    QMutexLocker locker(&m_mutex);
    return m_finished;
}

bool TaskHandle::isCancellationRequested() const noexcept
{
    return m_cancelled->load(std::memory_order_acquire);
}

OperationResult TaskHandle::result() const
{
    QMutexLocker locker(&m_mutex);
    return m_result;
}

void TaskHandle::cancel()
{
    m_cancelled->store(true, std::memory_order_release);
}

void TaskHandle::complete(const OperationResult &result)
{
    {
        QMutexLocker locker(&m_mutex);
        if (m_finished) {
            return;
        }
        m_result = result;
        m_finished = true;
    }
    emit finished(result);
}

TaskExecutor::TaskExecutor(QObject *parent)
    : QObject(parent)
{
    m_pool.setMaxThreadCount(qMax(2, QThread::idealThreadCount()));
    qRegisterMetaType<OperationResult>();
}

TaskExecutor::~TaskExecutor()
{
    shutdown();
}

TaskHandle *TaskExecutor::submit(const QString &name, TaskFunction function)
{
    auto *handle = new TaskHandle(name, this);
    if (!m_accepting) {
        handle->complete(OperationResult::failure(ErrorCode::Cancelled,
                                                  QStringLiteral("任务执行器正在关闭")));
        return handle;
    }

    m_active.insert(handle);
    emit taskStarted(name);
    const QPointer<TaskExecutor> executor(this);
    const QPointer<TaskHandle> guardedHandle(handle);
    const CancellationToken token = handle->token();

    auto *runnable = QRunnable::create([executor, guardedHandle, token, function = std::move(function)]() mutable {
        OperationResult result;
        try {
            if (token.isCancellationRequested()) {
                result = OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("任务已取消"));
            } else {
                result = function(token);
                if (token.isCancellationRequested() && result.ok) {
                    result = OperationResult::failure(ErrorCode::Cancelled, QStringLiteral("任务已取消"));
                }
            }
        } catch (const std::exception &exception) {
            result = OperationResult::failure(ErrorCode::InternalError,
                                              QString::fromUtf8(exception.what()));
        } catch (...) {
            result = OperationResult::failure(ErrorCode::InternalError,
                                              QStringLiteral("后台任务发生未知异常"));
        }

        if (!executor || !guardedHandle) {
            return;
        }
        QMetaObject::invokeMethod(executor, [executor, guardedHandle, result]() {
            if (!executor || !guardedHandle) {
                return;
            }
            guardedHandle->complete(result);
            executor->m_active.remove(guardedHandle);
            emit executor->taskFinished(guardedHandle->name(), result);
        }, Qt::QueuedConnection);
    });
    m_pool.start(runnable);
    return handle;
}

void TaskExecutor::cancelAll()
{
    for (TaskHandle *handle : std::as_const(m_active)) {
        handle->cancel();
    }
}

bool TaskExecutor::shutdown(int timeoutMs)
{
    m_accepting = false;
    cancelAll();
    return m_pool.waitForDone(timeoutMs);
}

} // namespace newvisi
