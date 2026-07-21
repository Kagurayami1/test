#include "app/AppContext.h"

#include <utility>

namespace newvisi {

AppContext::AppContext(QDir resourceRoot, QDir runtimeRoot, QObject *parent)
    : QObject(parent)
    , m_resources(std::move(resourceRoot), std::move(runtimeRoot))
    , m_log(m_resources.runtimePath(QStringLiteral("logs/newvisi.jsonl")), nullptr)
    , m_status(m_log, nullptr)
    , m_tasks(nullptr)
{
    m_log.append(LogLevel::Info, QStringLiteral("应用上下文已初始化"), QStringLiteral("app"));
}

AppContext::~AppContext()
{
    shutdown();
}

bool AppContext::shutdown(int timeoutMs)
{
    if (m_shutdown) {
        return true;
    }
    m_shutdown = true;
    const bool stopped = m_tasks.shutdown(timeoutMs);
    m_log.append(stopped ? LogLevel::Info : LogLevel::Warning,
                 stopped ? QStringLiteral("后台任务已停止") : QStringLiteral("后台任务停止超时"),
                 QStringLiteral("app"));
    return stopped;
}

} // namespace newvisi
