#ifndef NEWVISI_PAGEREGISTRY_H
#define NEWVISI_PAGEREGISTRY_H

#include "models/OperationResult.h"
#include "shell/PageDescriptor.h"

#include <QHash>
#include <QObject>
#include <QPointer>
#include <optional>

class QWidget;

namespace newvisi {

class PageRegistry : public QObject
{
    Q_OBJECT

public:
    explicit PageRegistry(QObject *parent = nullptr);

    OperationResult registerPage(PageDescriptor descriptor);
    OperationResult activate(PageId id, QWidget *host);
    void deactivateCurrent();

    bool isRegistered(PageId id) const;
    QWidget *instance(PageId id) const;
    int constructedPageCount() const;
    std::optional<PageId> currentPage() const { return m_current; }

signals:
    void pageCreated(newvisi::PageId id, QWidget *page);
    void pageActivated(newvisi::PageId id);
    void pageDeactivated(newvisi::PageId id);
    void visibleError(QString message);

private:
    struct Entry {
        PageDescriptor descriptor;
        QPointer<QWidget> widget;
    };

    static int key(PageId id) { return static_cast<int>(id); }

    QHash<int, Entry> m_entries;
    std::optional<PageId> m_current;
};

} // namespace newvisi

#endif // NEWVISI_PAGEREGISTRY_H
