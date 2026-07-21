#include "hardware/HardwareCallGuard.h"

#include <exception>

namespace newvisi {

OperationResult HardwareCallGuard::invoke(const QString &operation,
                                           const std::function<OperationResult()> &function)
{
    if (!function) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("硬件调用函数为空"));
    }
    try {
        return function();
    } catch (const std::exception &exception) {
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("%1失败：%2")
                                            .arg(operation, QString::fromUtf8(exception.what())),
                                        {{QStringLiteral("operation"), operation},
                                         {QStringLiteral("exception"), QString::fromUtf8(exception.what())}});
    } catch (...) {
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("%1发生未知异常").arg(operation),
                                        {{QStringLiteral("operation"), operation}});
    }
}

} // namespace newvisi
