#ifndef NEWVISI_EXECUTIONSTATEMACHINE_H
#define NEWVISI_EXECUTIONSTATEMACHINE_H

#include "models/ExecutionTypes.h"
#include "models/OperationResult.h"

#include <QObject>

namespace newvisi {

class ExecutionStateMachine : public QObject
{
    Q_OBJECT

public:
    explicit ExecutionStateMachine(QObject *parent = nullptr) : QObject(parent) {}
    ExecutionState state() const noexcept { return m_state; }
    OperationResult apply(ExecutionEvent event);

signals:
    void stateChanged(newvisi::ExecutionState previous, newvisi::ExecutionState current);

private:
    ExecutionState m_state = ExecutionState::Idle;
};

} // namespace newvisi

Q_DECLARE_METATYPE(newvisi::ExecutionState)

#endif // NEWVISI_EXECUTIONSTATEMACHINE_H
