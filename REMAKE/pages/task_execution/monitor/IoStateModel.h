#ifndef NEWVISI_IOSTATEMODEL_H
#define NEWVISI_IOSTATEMODEL_H

#include "models/HardwareTypes.h"

#include <QAbstractListModel>
#include <QColor>

namespace newvisi {

class IoStateModel final : public QAbstractListModel
{
    Q_OBJECT

public:
    enum Role {
        NameRole = Qt::UserRole + 1,
        DirectionRole,
        ChannelRole,
        ValueRole,
        AvailableRole,
        StateTextRole,
        ColorRole,
    };

    explicit IoStateModel(QObject *parent = nullptr);

    int rowCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index,
                  int role = Qt::DisplayRole) const override;
    QHash<int, QByteArray> roleNames() const override;

    void applySnapshot(const IoSnapshot &snapshot,
                       ConnectionState connectionState,
                       const QString &detail = {});
    QString connectionSummary() const;
    ConnectionState connectionState() const noexcept { return m_connectionState; }

signals:
    void connectionSummaryChanged();

private:
    struct Row
    {
        QString direction;
        int channel = 0;
        bool value = false;
        bool available = false;
    };

    static bool isConnected(ConnectionState state);
    static QColor colorForRow(const Row &row);
    static bool sameRows(const QVector<Row> &left, const QVector<Row> &right);
    QVector<Row> rowsForSnapshot(const IoSnapshot &snapshot,
                                 ConnectionState state) const;

    QVector<Row> m_rows;
    ConnectionState m_connectionState = ConnectionState::OfflineStub;
    QString m_connectionDetail;
};

} // namespace newvisi

#endif // NEWVISI_IOSTATEMODEL_H
