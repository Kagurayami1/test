#ifndef NEWVISI_CANCELLATIONTOKEN_H
#define NEWVISI_CANCELLATIONTOKEN_H

#include <atomic>
#include <memory>

namespace newvisi {

class CancellationToken
{
public:
    CancellationToken()
        : m_flag(std::make_shared<std::atomic_bool>(false))
    {
    }

    explicit CancellationToken(std::shared_ptr<std::atomic_bool> flag)
        : m_flag(std::move(flag))
    {
    }

    bool isCancellationRequested() const noexcept
    {
        return m_flag && m_flag->load(std::memory_order_acquire);
    }

private:
    std::shared_ptr<std::atomic_bool> m_flag;
};

} // namespace newvisi

#endif // NEWVISI_CANCELLATIONTOKEN_H
