#include "services/ExecutionStateMachine.h"

#include <optional>

namespace newvisi {

OperationResult ExecutionStateMachine::apply(ExecutionEvent event)
{
    std::optional<ExecutionState> next;
    if (event == ExecutionEvent::Disconnect) {
        next = ExecutionState::Disconnected;
    } else {
        switch (m_state) {
        case ExecutionState::Idle:
            if (event == ExecutionEvent::Prepare) next = ExecutionState::Preparing;
            break;
        case ExecutionState::Preparing:
            if (event == ExecutionEvent::Start) next = ExecutionState::Running;
            else if (event == ExecutionEvent::Cancel) next = ExecutionState::Cancelling;
            else if (event == ExecutionEvent::Fail) next = ExecutionState::Failed;
            break;
        case ExecutionState::Running:
            if (event == ExecutionEvent::Pause) next = ExecutionState::Paused;
            else if (event == ExecutionEvent::Cancel) next = ExecutionState::Cancelling;
            else if (event == ExecutionEvent::Finish) next = ExecutionState::Completed;
            else if (event == ExecutionEvent::Fail) next = ExecutionState::Failed;
            break;
        case ExecutionState::Paused:
            if (event == ExecutionEvent::Resume) next = ExecutionState::Running;
            else if (event == ExecutionEvent::Cancel) next = ExecutionState::Cancelling;
            else if (event == ExecutionEvent::Fail) next = ExecutionState::Failed;
            break;
        case ExecutionState::Cancelling:
            if (event == ExecutionEvent::Finish) next = ExecutionState::Completed;
            else if (event == ExecutionEvent::Fail) next = ExecutionState::Failed;
            break;
        case ExecutionState::Completed:
        case ExecutionState::Failed:
            if (event == ExecutionEvent::Reset) next = ExecutionState::Idle;
            break;
        case ExecutionState::Disconnected:
            if (event == ExecutionEvent::Reconnect) next = ExecutionState::Idle;
            break;
        }
    }

    if (!next.has_value() || *next == m_state) {
        return OperationResult::failure(ErrorCode::InvalidArgument,
                                        QStringLiteral("不允许从 %1 执行当前状态转换")
                                            .arg(executionStateName(m_state)),
                                        {{QStringLiteral("state"), executionStateName(m_state)}});
    }
    const ExecutionState previous = m_state;
    m_state = *next;
    emit stateChanged(previous, m_state);
    return OperationResult::success();
}

} // namespace newvisi
