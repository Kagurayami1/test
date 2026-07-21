#ifndef NEWVISI_OPERATIONRESULT_H
#define NEWVISI_OPERATIONRESULT_H

#include <QMetaType>
#include <QString>
#include <QVariantMap>

namespace newvisi {

enum class ErrorCode {
    None,
    InvalidArgument,
    NotFound,
    InvalidFormat,
    NotRegistered,
    NotConnected,
    NotIntegrated,
    Busy,
    Cancelled,
    Timeout,
    IoError,
    BackendError,
    InternalError
};

struct OperationResult
{
    bool ok = true;
    ErrorCode code = ErrorCode::None;
    QString message;
    QVariantMap details;

    static OperationResult success(const QString &message = {}, const QVariantMap &details = {})
    {
        return {true, ErrorCode::None, message, details};
    }

    static OperationResult failure(ErrorCode code, const QString &message,
                                   const QVariantMap &details = {})
    {
        return {false, code, message, details};
    }

    explicit operator bool() const noexcept { return ok; }
};

} // namespace newvisi

Q_DECLARE_METATYPE(newvisi::OperationResult)
Q_DECLARE_METATYPE(newvisi::ErrorCode)

#endif // NEWVISI_OPERATIONRESULT_H
