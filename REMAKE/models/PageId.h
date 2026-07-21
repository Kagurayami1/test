#ifndef NEWVISI_PAGEID_H
#define NEWVISI_PAGEID_H

#include <QString>
#include <QMetaType>

namespace newvisi {

enum class PageId {
    TaskExecution,
    WorkpieceManager,
    DeviceManagement,
    GlobalParams,
    ProductionReport
};

inline QString pageIdKey(PageId id)
{
    switch (id) {
    case PageId::TaskExecution: return QStringLiteral("task-exec");
    case PageId::WorkpieceManager: return QStringLiteral("workpiece-mgr");
    case PageId::DeviceManagement: return QStringLiteral("device-mgr");
    case PageId::GlobalParams: return QStringLiteral("global-params");
    case PageId::ProductionReport: return QStringLiteral("report");
    }
    return QStringLiteral("unknown");
}

inline QString pageIdTitle(PageId id)
{
    switch (id) {
    case PageId::TaskExecution: return QStringLiteral("任务执行");
    case PageId::WorkpieceManager: return QStringLiteral("工件管理");
    case PageId::DeviceManagement: return QStringLiteral("设备管理");
    case PageId::GlobalParams: return QStringLiteral("全局参数");
    case PageId::ProductionReport: return QStringLiteral("生产报表");
    }
    return QStringLiteral("未知页面");
}

} // namespace newvisi

Q_DECLARE_METATYPE(newvisi::PageId)

#endif // NEWVISI_PAGEID_H
