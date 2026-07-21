#ifndef NEWVISI_MUJOCO_RUNTIME_H
#define NEWVISI_MUJOCO_RUNTIME_H

#include "models/OperationResult.h"

#include <QLibrary>
#include <QVector>

namespace newvisi {

class MujocoRuntime
{
public:
    MujocoRuntime() = default;
    ~MujocoRuntime();

    MujocoRuntime(const MujocoRuntime &) = delete;
    MujocoRuntime &operator=(const MujocoRuntime &) = delete;

    OperationResult openModel(const QString &xmlPath, const QString &libraryPath = {});
    OperationResult step(int count = 1);
    OperationResult reset();
    OperationResult jointPositions(int offset, int count, QVector<double> &positions) const;
    OperationResult jointVelocities(int offset, int count, QVector<double> &velocities) const;
    OperationResult setJointPositions(int offset, const QVector<double> &positions);
    OperationResult zeroJointVelocities(int offset, int count);
    OperationResult setControlValues(int offset, const QVector<double> &values);
    void closeModel();

    bool hasModel() const noexcept { return m_model != nullptr && m_data != nullptr; }
    QString loadedLibraryPath() const { return m_library.fileName(); }
    void *modelHandle() const noexcept { return m_model; }
    void *dataHandle() const noexcept { return m_data; }
    QFunctionPointer resolve(const char *symbol);
    QString versionString() const;

private:
    struct Model;
    struct Data;

    using LoadXmlFunction = Model *(*)(const char *, const void *, char *, int);
    using MakeDataFunction = Data *(*)(const Model *);
    using DeleteDataFunction = void (*)(Data *);
    using DeleteModelFunction = void (*)(Model *);
    using StepFunction = void (*)(const Model *, Data *);
    using ResetDataKeyframeFunction = void (*)(const Model *, Data *, int);
    using ForwardFunction = void (*)(const Model *, Data *);
    using StateSizeFunction = int (*)(const Model *, int);
    using GetStateFunction = void (*)(const Model *, const Data *, double *, int);
    using SetStateFunction = void (*)(const Model *, Data *, const double *, int);
    using VersionStringFunction = const char *(*)();

    OperationResult loadLibrary(const QString &libraryPath);
    void clearFunctions();

    QLibrary m_library;
    Model *m_model = nullptr;
    Data *m_data = nullptr;
    LoadXmlFunction m_loadXml = nullptr;
    MakeDataFunction m_makeData = nullptr;
    DeleteDataFunction m_deleteData = nullptr;
    DeleteModelFunction m_deleteModel = nullptr;
    StepFunction m_step = nullptr;
    ResetDataKeyframeFunction m_resetDataKeyframe = nullptr;
    ForwardFunction m_forward = nullptr;
    StateSizeFunction m_stateSize = nullptr;
    GetStateFunction m_getState = nullptr;
    SetStateFunction m_setState = nullptr;
    VersionStringFunction m_versionString = nullptr;
};

} // namespace newvisi

#endif // NEWVISI_MUJOCO_RUNTIME_H
