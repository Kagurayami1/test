#include "hardware/HardwareParameterValidator.h"

namespace newvisi {

OperationResult HardwareParameterValidator::validate(const QVector<DeviceParameterSpec> &specs,
                                                       const QVariantMap &parameters,
                                                       QVariantMap &normalized)
{
    normalized.clear();
    for (const DeviceParameterSpec &spec : specs) {
        QVariant value = parameters.value(spec.key, spec.defaultValue);
        if (!value.isValid()) {
            return OperationResult::failure(ErrorCode::InvalidArgument,
                                            QStringLiteral("缺少设备参数：%1").arg(spec.label),
                                            {{QStringLiteral("field"), spec.key}});
        }
        if (!value.convert(QMetaType(spec.type))) {
            return OperationResult::failure(ErrorCode::InvalidArgument,
                                            QStringLiteral("设备参数类型错误：%1").arg(spec.label),
                                            {{QStringLiteral("field"), spec.key}});
        }
        if (spec.minimum.has_value() && value.toDouble() < *spec.minimum) {
            return OperationResult::failure(ErrorCode::InvalidArgument,
                                            QStringLiteral("设备参数低于最小值：%1").arg(spec.label),
                                            {{QStringLiteral("field"), spec.key}});
        }
        if (spec.maximum.has_value() && value.toDouble() > *spec.maximum) {
            return OperationResult::failure(ErrorCode::InvalidArgument,
                                            QStringLiteral("设备参数高于最大值：%1").arg(spec.label),
                                            {{QStringLiteral("field"), spec.key}});
        }
        if (!spec.choices.isEmpty() && !spec.choices.contains(value)) {
            return OperationResult::failure(ErrorCode::InvalidArgument,
                                            QStringLiteral("设备参数不在允许范围：%1").arg(spec.label),
                                            {{QStringLiteral("field"), spec.key}});
        }
        normalized.insert(spec.key, value);
    }
    return OperationResult::success();
}

} // namespace newvisi
