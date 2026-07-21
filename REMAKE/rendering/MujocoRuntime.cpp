#include "rendering/MujocoRuntime.h"

#include <QCoreApplication>
#include <QFile>
#include <QFileInfo>

namespace newvisi {
namespace {

constexpr int StateQpos = 1 << 1;
constexpr int StateQvel = 1 << 2;
constexpr int StateCtrl = 1 << 6;

} // namespace

MujocoRuntime::~MujocoRuntime()
{
    closeModel();
    if (m_library.isLoaded()) m_library.unload();
    clearFunctions();
}

OperationResult MujocoRuntime::loadLibrary(const QString &libraryPath)
{
    if (m_library.isLoaded()) return OperationResult::success();

    QStringList candidates;
    if (!libraryPath.trimmed().isEmpty()) candidates.append(libraryPath.trimmed());
    const QString environmentPath = qEnvironmentVariable("NEWVISI_MUJOCO_LIBRARY").trimmed();
    if (!environmentPath.isEmpty() && !candidates.contains(environmentPath)) {
        candidates.append(environmentPath);
    }
    candidates.append(QCoreApplication::applicationDirPath() + QStringLiteral("/mujoco.dll"));
    candidates.append(QStringLiteral("mujoco"));

    QStringList errors;
    for (const QString &candidate : candidates) {
        m_library.setFileName(candidate);
        if (m_library.load()) break;
        errors.append(QStringLiteral("%1: %2").arg(candidate, m_library.errorString()));
    }
    if (!m_library.isLoaded()) {
        return OperationResult::failure(
            ErrorCode::NotIntegrated,
            QStringLiteral("未找到可用的 MuJoCo 运行库；可部署 mujoco.dll 或设置 NEWVISI_MUJOCO_LIBRARY"),
            {{QStringLiteral("attempts"), errors}});
    }

    m_loadXml = reinterpret_cast<LoadXmlFunction>(m_library.resolve("mj_loadXML"));
    m_makeData = reinterpret_cast<MakeDataFunction>(m_library.resolve("mj_makeData"));
    m_deleteData = reinterpret_cast<DeleteDataFunction>(m_library.resolve("mj_deleteData"));
    m_deleteModel = reinterpret_cast<DeleteModelFunction>(m_library.resolve("mj_deleteModel"));
    m_step = reinterpret_cast<StepFunction>(m_library.resolve("mj_step"));
    m_resetDataKeyframe = reinterpret_cast<ResetDataKeyframeFunction>(
        m_library.resolve("mj_resetDataKeyframe"));
    m_forward = reinterpret_cast<ForwardFunction>(m_library.resolve("mj_forward"));
    m_stateSize = reinterpret_cast<StateSizeFunction>(m_library.resolve("mj_stateSize"));
    m_getState = reinterpret_cast<GetStateFunction>(m_library.resolve("mj_getState"));
    m_setState = reinterpret_cast<SetStateFunction>(m_library.resolve("mj_setState"));
    m_versionString = reinterpret_cast<VersionStringFunction>(m_library.resolve("mj_versionString"));
    if (!m_loadXml || !m_makeData || !m_deleteData || !m_deleteModel || !m_step
        || !m_resetDataKeyframe || !m_forward
        || !m_stateSize || !m_getState || !m_setState
        || !m_versionString) {
        const QString loadedPath = m_library.fileName();
        clearFunctions();
        m_library.unload();
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("MuJoCo 运行库缺少所需 C API 导出"),
                                        {{QStringLiteral("library"), loadedPath}});
    }
    return OperationResult::success({}, {{QStringLiteral("library"), m_library.fileName()}});
}

OperationResult MujocoRuntime::openModel(const QString &xmlPath, const QString &libraryPath)
{
    closeModel();
    const QFileInfo modelFile(xmlPath);
    if (!modelFile.isFile()) {
        return OperationResult::failure(ErrorCode::NotFound,
                                        QStringLiteral("MuJoCo 模型不存在：%1").arg(xmlPath));
    }
    OperationResult result = loadLibrary(libraryPath);
    if (!result) return result;

    QByteArray errorBuffer(2048, '\0');
    const QByteArray nativePath = QFile::encodeName(modelFile.absoluteFilePath());
    m_model = m_loadXml(nativePath.constData(), nullptr, errorBuffer.data(), errorBuffer.size());
    if (!m_model) {
        return OperationResult::failure(ErrorCode::InvalidFormat,
                                        QStringLiteral("MuJoCo 无法加载模型：%1")
                                            .arg(QString::fromLocal8Bit(errorBuffer.constData())),
                                        {{QStringLiteral("path"), modelFile.absoluteFilePath()}});
    }
    m_data = m_makeData(m_model);
    if (!m_data) {
        m_deleteModel(m_model);
        m_model = nullptr;
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("MuJoCo 无法创建运行数据"));
    }
    // This matches the old mainline: keyframe 0 is the model's home pose when
    // present, and MuJoCo falls back to the regular reset state otherwise.
    m_resetDataKeyframe(m_model, m_data, 0);
    m_forward(m_model, m_data);
    return OperationResult::success({},
                                    {{QStringLiteral("model"), modelFile.absoluteFilePath()},
                                     {QStringLiteral("library"), m_library.fileName()}});
}

OperationResult MujocoRuntime::step(int count)
{
    if (!hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未启动"));
    }
    if (count <= 0) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("仿真步数必须大于零"));
    }
    for (int index = 0; index < count; ++index) m_step(m_model, m_data);
    return OperationResult::success({}, {{QStringLiteral("steps"), count}});
}

OperationResult MujocoRuntime::reset()
{
    if (!hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未启动"));
    }
    m_resetDataKeyframe(m_model, m_data, 0);
    m_forward(m_model, m_data);
    return OperationResult::success();
}

OperationResult MujocoRuntime::jointPositions(int offset, int count,
                                              QVector<double> &positions) const
{
    positions.clear();
    if (!hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未启动"));
    }
    const int stateSize = m_stateSize(m_model, StateQpos);
    if (stateSize < 0) {
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("MuJoCo 无法读取关节状态大小"));
    }
    if (offset < 0 || count < 0 || offset > stateSize || count > stateSize - offset) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("关节状态范围无效：offset=%1 count=%2 size=%3")
                .arg(offset).arg(count).arg(stateSize));
    }

    QVector<double> state(stateSize);
    if (stateSize > 0) m_getState(m_model, m_data, state.data(), StateQpos);
    positions.reserve(count);
    for (int index = 0; index < count; ++index) {
        positions.append(state[offset + index]);
    }
    return OperationResult::success({}, {{QStringLiteral("count"), count}});
}

OperationResult MujocoRuntime::setJointPositions(int offset, const QVector<double> &positions)
{
    if (!hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未启动"));
    }
    const int stateSize = m_stateSize(m_model, StateQpos);
    if (stateSize < 0) {
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("MuJoCo 无法读取关节状态大小"));
    }
    if (offset < 0 || offset > stateSize || positions.size() > stateSize - offset) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("关节目标范围无效：offset=%1 count=%2 size=%3")
                .arg(offset).arg(positions.size()).arg(stateSize));
    }

    QVector<double> state(stateSize);
    if (stateSize > 0) m_getState(m_model, m_data, state.data(), StateQpos);
    for (int index = 0; index < positions.size(); ++index) {
        state[offset + index] = positions[index];
    }
    if (stateSize > 0) m_setState(m_model, m_data, state.constData(), StateQpos);
    m_forward(m_model, m_data);
    return OperationResult::success({}, {{QStringLiteral("count"), positions.size()}});
}

OperationResult MujocoRuntime::jointVelocities(int offset, int count,
                                               QVector<double> &velocities) const
{
    velocities.clear();
    if (!hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未启动"));
    }
    const int stateSize = m_stateSize(m_model, StateQvel);
    if (offset < 0 || count < 0 || offset > stateSize || count > stateSize - offset) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("关节速度范围无效：offset=%1 count=%2 size=%3")
                .arg(offset).arg(count).arg(stateSize));
    }
    QVector<double> state(stateSize);
    if (stateSize > 0) m_getState(m_model, m_data, state.data(), StateQvel);
    velocities.reserve(count);
    for (int index = 0; index < count; ++index) {
        velocities.append(state[offset + index]);
    }
    return OperationResult::success({}, {{QStringLiteral("count"), count}});
}

OperationResult MujocoRuntime::zeroJointVelocities(int offset, int count)
{
    if (!hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未启动"));
    }
    const int stateSize = m_stateSize(m_model, StateQvel);
    if (offset < 0 || count < 0 || offset > stateSize || count > stateSize - offset) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("关节速度范围无效：offset=%1 count=%2 size=%3")
                .arg(offset).arg(count).arg(stateSize));
    }
    QVector<double> state(stateSize);
    if (stateSize > 0) m_getState(m_model, m_data, state.data(), StateQvel);
    for (int index = 0; index < count; ++index) state[offset + index] = 0.0;
    if (stateSize > 0) m_setState(m_model, m_data, state.constData(), StateQvel);
    m_forward(m_model, m_data);
    return OperationResult::success({}, {{QStringLiteral("count"), count}});
}

OperationResult MujocoRuntime::setControlValues(int offset,
                                                const QVector<double> &values)
{
    if (!hasModel()) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("MuJoCo 模型尚未启动"));
    }
    const int stateSize = m_stateSize(m_model, StateCtrl);
    if (stateSize < 0) {
        return OperationResult::failure(ErrorCode::BackendError,
                                        QStringLiteral("MuJoCo 无法读取控制状态大小"));
    }
    if (offset < 0 || offset > stateSize || values.size() > stateSize - offset) {
        return OperationResult::failure(
            ErrorCode::InvalidArgument,
            QStringLiteral("控制目标范围无效：offset=%1 count=%2 size=%3")
                .arg(offset).arg(values.size()).arg(stateSize));
    }

    QVector<double> state(stateSize);
    if (stateSize > 0) m_getState(m_model, m_data, state.data(), StateCtrl);
    for (int index = 0; index < values.size(); ++index) {
        state[offset + index] = values[index];
    }
    if (stateSize > 0) m_setState(m_model, m_data, state.constData(), StateCtrl);
    m_forward(m_model, m_data);
    return OperationResult::success({}, {{QStringLiteral("count"), values.size()}});
}

QFunctionPointer MujocoRuntime::resolve(const char *symbol)
{
    if (!m_library.isLoaded() || !symbol || !*symbol) return nullptr;
    return m_library.resolve(symbol);
}

QString MujocoRuntime::versionString() const
{
    if (!m_library.isLoaded() || !m_versionString) return {};
    const char *version = m_versionString();
    return version ? QString::fromLatin1(version) : QString();
}

void MujocoRuntime::closeModel()
{
    if (m_data && m_deleteData) m_deleteData(m_data);
    if (m_model && m_deleteModel) m_deleteModel(m_model);
    m_data = nullptr;
    m_model = nullptr;
}

void MujocoRuntime::clearFunctions()
{
    m_loadXml = nullptr;
    m_makeData = nullptr;
    m_deleteData = nullptr;
    m_deleteModel = nullptr;
    m_step = nullptr;
    m_resetDataKeyframe = nullptr;
    m_forward = nullptr;
    m_stateSize = nullptr;
    m_getState = nullptr;
    m_setState = nullptr;
    m_versionString = nullptr;
}

} // namespace newvisi
