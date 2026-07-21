#ifndef NEWVISI_TASKEXECUTOR_H
#define NEWVISI_TASKEXECUTOR_H

#include "models/CancellationToken.h"
#include "models/OperationResult.h"

#include <QMutex>
#include <QObject>
#include <QSet>
#include <QThreadPool>
#include <atomic>
#include <functional>
#include <memory>

namespace newvisi {

class TaskHandle : public QObject
{
    Q_OBJECT

public:
    QString name() const { return m_name; }
    bool isFinished() const;
    bool isCancellationRequested() const noexcept;
    OperationResult result() const;

public slots:
    void cancel();

signals:
    void finished(newvisi::OperationResult result);

private:
    friend class TaskExecutor;
    explicit TaskHandle(QString name, QObject *parent = nullptr);
    CancellationToken token() const { return CancellationToken(m_cancelled); }
    void complete(const OperationResult &result);

    QString m_name;
    std::shared_ptr<std::atomic_bool> m_cancelled;
    mutable QMutex m_mutex;
    bool m_finished = false;
    OperationResult m_result = OperationResult::failure(ErrorCode::Busy, QStringLiteral("任务尚未完成"));
};

class TaskExecutor : public QObject
{
    Q_OBJECT

public:
    using TaskFunction = std::function<OperationResult(const CancellationToken &)>;

    explicit TaskExecutor(QObject *parent = nullptr);
    ~TaskExecutor() override;

    TaskHandle *submit(const QString &name, TaskFunction function);
    int activeTaskCount() const { return m_active.size(); }
    void cancelAll();
    bool shutdown(int timeoutMs = 5000);

signals:
    void taskStarted(QString name);
    void taskFinished(QString name, newvisi::OperationResult result);

private:
    QThreadPool m_pool;
    QSet<TaskHandle *> m_active;
    bool m_accepting = true;
};

} // namespace newvisi

#endif // NEWVISI_TASKEXECUTOR_H
