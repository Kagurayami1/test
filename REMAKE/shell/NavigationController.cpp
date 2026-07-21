#include "shell/NavigationController.h"

#include "shell/PageRegistry.h"

#include <QWidget>

namespace newvisi {

NavigationController::NavigationController(PageRegistry &registry, HostResolver hostResolver,
                                           QObject *parent)
    : QObject(parent)
    , m_registry(registry)
    , m_hostResolver(std::move(hostResolver))
{
}

OperationResult NavigationController::navigate(const QString &pageKey)
{
    const QString canonicalKey = canonicalPageKey(pageKey);
    const std::optional<PageId> pageId = pageIdForKey(canonicalKey);
    if (!pageId) {
        const QString message = QStringLiteral("页面键未注册：%1").arg(pageKey);
        emit visibleError(message);
        return OperationResult::failure(ErrorCode::NotRegistered, message);
    }
    if (m_active && canonicalKey == m_currentPageKey) {
        return OperationResult::success();
    }

    QWidget *host = m_hostResolver ? m_hostResolver(*pageId) : nullptr;
    const OperationResult result = m_registry.activate(*pageId, host);
    if (!result) {
        return result;
    }
    m_currentPageKey = canonicalKey;
    m_active = true;
    emit pageActivated(canonicalKey, *pageId, host);
    return OperationResult::success();
}

void NavigationController::deactivateCurrent()
{
    if (!m_active) {
        return;
    }
    m_registry.deactivateCurrent();
    m_active = false;
}

QString NavigationController::canonicalPageKey(const QString &pageKey)
{
    if (pageKey.isEmpty()) {
        return QStringLiteral("task-exec");
    }
    if (pageKey == QStringLiteral("global-params")) {
        return QStringLiteral("global-params-welding");
    }
    return pageKey;
}

std::optional<PageId> NavigationController::pageIdForKey(const QString &pageKey)
{
    const QString canonicalKey = canonicalPageKey(pageKey);
    if (canonicalKey == QStringLiteral("task-exec")) return PageId::TaskExecution;
    if (canonicalKey == QStringLiteral("workpiece-mgr")) return PageId::WorkpieceManager;
    if (canonicalKey == QStringLiteral("device-mgr")) return PageId::DeviceManagement;
    if (canonicalKey == QStringLiteral("report")) return PageId::ProductionReport;
    if (canonicalKey == QStringLiteral("global-params-calibration")
        || canonicalKey == QStringLiteral("global-params-welding")
        || canonicalKey == QStringLiteral("global-params-system")
        || canonicalKey == QStringLiteral("global-params-workpiece")
        || canonicalKey == QStringLiteral("global-params-security")) {
        return PageId::GlobalParams;
    }
    return std::nullopt;
}

bool NavigationController::isKnownPageKey(const QString &pageKey)
{
    return pageIdForKey(pageKey).has_value();
}

} // namespace newvisi
