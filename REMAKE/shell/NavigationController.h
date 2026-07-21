#ifndef NEWVISI_NAVIGATIONCONTROLLER_H
#define NEWVISI_NAVIGATIONCONTROLLER_H

#include "models/OperationResult.h"
#include "models/PageId.h"

#include <QObject>

#include <functional>
#include <optional>

class QWidget;

namespace newvisi {

class PageRegistry;

class NavigationController : public QObject
{
    Q_OBJECT

public:
    using HostResolver = std::function<QWidget *(PageId)>;

    NavigationController(PageRegistry &registry, HostResolver hostResolver,
                         QObject *parent = nullptr);

    OperationResult navigate(const QString &pageKey);
    void deactivateCurrent();
    QString currentPageKey() const { return m_currentPageKey; }
    bool hasActivePage() const noexcept { return m_active; }

    static QString canonicalPageKey(const QString &pageKey);
    static std::optional<PageId> pageIdForKey(const QString &pageKey);
    static bool isKnownPageKey(const QString &pageKey);

signals:
    void pageActivated(const QString &pageKey, newvisi::PageId pageId, QWidget *host);
    void visibleError(const QString &message);

private:
    PageRegistry &m_registry;
    HostResolver m_hostResolver;
    QString m_currentPageKey;
    bool m_active = false;
};

} // namespace newvisi

#endif // NEWVISI_NAVIGATIONCONTROLLER_H
