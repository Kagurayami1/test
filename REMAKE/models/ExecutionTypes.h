#ifndef NEWVISI_EXECUTIONTYPES_H
#define NEWVISI_EXECUTIONTYPES_H

#include <QString>

namespace newvisi {

enum class ExecutionState {
    Idle,
    Preparing,
    Running,
    Paused,
    Cancelling,
    Completed,
    Failed,
    Disconnected
};

enum class ExecutionEvent {
    Prepare,
    Start,
    Pause,
    Resume,
    Cancel,
    Finish,
    Fail,
    Reset,
    Disconnect,
    Reconnect
};

inline QString executionStateName(ExecutionState state)
{
    switch (state) {
    case ExecutionState::Idle: return QStringLiteral("idle");
    case ExecutionState::Preparing: return QStringLiteral("preparing");
    case ExecutionState::Running: return QStringLiteral("running");
    case ExecutionState::Paused: return QStringLiteral("paused");
    case ExecutionState::Cancelling: return QStringLiteral("cancelling");
    case ExecutionState::Completed: return QStringLiteral("completed");
    case ExecutionState::Failed: return QStringLiteral("failed");
    case ExecutionState::Disconnected: return QStringLiteral("disconnected");
    }
    return QStringLiteral("unknown");
}

} // namespace newvisi

#endif // NEWVISI_EXECUTIONTYPES_H
