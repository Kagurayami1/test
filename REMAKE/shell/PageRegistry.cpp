#include "shell/PageRegistry.h"

#include "shell/IPageLifecycle.h"

#include <QVBoxLayout>
#include <QWidget>

#include <utility>

namespace newvisi {

PageRegistry::PageRegistry(QObject *parent)
    : QObject(parent)
{
    qRegisterMetaType<PageId>();
}

OperationResult PageRegistry::registerPage(PageDescriptor descriptor)
{
    const int entryKey = key(descriptor.id);
    if (!descriptor.factory) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("页面 %1 缺少工厂").arg(descriptor.title));
    }
    if (m_entries.contains(entryKey)) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("页面重复注册：%1").arg(pageIdKey(descriptor.id)));
    }
    m_entries.insert(entryKey, Entry{std::move(descriptor), {}});
    return OperationResult::success();
}

OperationResult PageRegistry::activate(PageId id, QWidget *host)
{
    auto iterator = m_entries.find(key(id));
    if (iterator == m_entries.end()) {
        const QString message = QStringLiteral("页面未注册：%1").arg(pageIdKey(id));
        emit visibleError(message);
        return OperationResult::failure(ErrorCode::NotRegistered, message);
    }
    if (!host) {
        const QString message = QStringLiteral("页面容器不存在：%1").arg(iterator->descriptor.title);
        emit visibleError(message);
        return OperationResult::failure(ErrorCode::InvalidArgument, message);
    }

    if (m_current && *m_current != id) {
        deactivateCurrent();
    }

    if (!iterator->widget) {
        QWidget *page = iterator->descriptor.factory(host);
        if (!page) {
            const QString message = QStringLiteral("页面工厂创建失败：%1").arg(iterator->descriptor.title);
            emit visibleError(message);
            return OperationResult::failure(ErrorCode::InternalError, message);
        }
        page->setParent(host);
        QLayout *layout = host->layout();
        if (!layout) {
            auto *newLayout = new QVBoxLayout(host);
            newLayout->setContentsMargins(0, 0, 0, 0);
            layout = newLayout;
        }
        layout->addWidget(page);
        iterator->widget = page;
        emit pageCreated(id, page);
    }

    if (auto *lifecycle = dynamic_cast<IPageLifecycle *>(iterator->widget.data())) {
        const OperationResult result = lifecycle->onPageActivated();
        if (!result) {
            emit visibleError(result.message);
            return result;
        }
    }
    m_current = id;
    iterator->widget->show();
    emit pageActivated(id);
    return OperationResult::success();
}

void PageRegistry::deactivateCurrent()
{
    if (!m_current) {
        return;
    }
    const PageId id = *m_current;
    auto iterator = m_entries.find(key(id));
    if (iterator != m_entries.end() && iterator->widget) {
        if (auto *lifecycle = dynamic_cast<IPageLifecycle *>(iterator->widget.data())) {
            lifecycle->onPageDeactivated();
        }
    }
    m_current.reset();
    emit pageDeactivated(id);
}

bool PageRegistry::isRegistered(PageId id) const
{
    return m_entries.contains(key(id));
}

QWidget *PageRegistry::instance(PageId id) const
{
    const auto iterator = m_entries.constFind(key(id));
    return iterator == m_entries.cend() ? nullptr : iterator->widget.data();
}

int PageRegistry::constructedPageCount() const
{
    int count = 0;
    for (const Entry &entry : m_entries) {
        if (entry.widget) {
            ++count;
        }
    }
    return count;
}

} // namespace newvisi
