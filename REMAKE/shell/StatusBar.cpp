#include "shell/StatusBar.h"

#include "models/AppStatusModel.h"

#include <QLabel>
#include <QStyle>

namespace newvisi {

StatusBar::StatusBar(QWidget *parent)
    : QFrame(parent)
{
}

void StatusBar::initialize(AppStatusModel &model)
{
    if (m_model == &model) {
        return;
    }
    if (m_model) {
        disconnect(m_model, nullptr, this, nullptr);
    }
    m_model = &model;
    connect(&model, &AppStatusModel::latestStatusChanged,
            this, &StatusBar::refreshLatestStatus);
    connect(&model, &AppStatusModel::telemetryChanged,
            this, &StatusBar::refreshTelemetry);

    refreshLatestStatus();
    refreshTelemetry();
    if (auto *version = findChild<QLabel *>(QStringLiteral("versionLabel"))) {
        version->setText(model.versionText());
    }
}

void StatusBar::refreshLatestStatus()
{
    if (!m_model) {
        return;
    }
    if (auto *latest = findChild<QLabel *>(QStringLiteral("latestStatusLabel"))) {
        latest->setText(m_model->latestStatusText());
    }
}

void StatusBar::refreshTelemetry()
{
    if (!m_model) {
        return;
    }
    if (auto *tcp = findChild<QLabel *>(QStringLiteral("tcpStatusLabel"))) {
        tcp->setText(m_model->tcpText());
    }
    if (auto *electric = findChild<QLabel *>(QStringLiteral("electricStatusLabel"))) {
        electric->setText(m_model->electricText());
    }
    if (auto *state = findChild<QLabel *>(QStringLiteral("systemStatusLabel"))) {
        state->setText(m_model->currentStateText());
        state->setProperty("statusTone", m_model->statusTone());
        state->style()->unpolish(state);
        state->style()->polish(state);
    }
}

} // namespace newvisi
