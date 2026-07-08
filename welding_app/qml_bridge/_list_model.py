from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt


class DictListModel(QAbstractListModel):
    """Small role-based list model for QML dictionaries."""

    def __init__(self, roles: Iterable[str], rows: Iterable[Mapping[str, Any]] | None = None) -> None:
        super().__init__()
        self._roles = tuple(roles)
        self._role_numbers = {Qt.ItemDataRole.UserRole + i + 1: role for i, role in enumerate(self._roles)}
        self._rows: list[dict[str, Any]] = [dict(row) for row in (rows or [])]

    def roleNames(self) -> dict[int, QByteArray]:  # noqa: N802
        return {role: QByteArray(name.encode("utf-8")) for role, name in self._role_numbers.items()}

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self._rows)

    def data(self, index: QModelIndex, role: int = int(Qt.ItemDataRole.DisplayRole)) -> Any:
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        role_name = self._role_numbers.get(role)
        if role_name is None:
            return None
        return self._rows[index.row()].get(role_name)

    def rows(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._rows]

    def row_at(self, row: int) -> dict[str, Any] | None:
        if 0 <= row < len(self._rows):
            return dict(self._rows[row])
        return None

    def replace_rows(self, rows: Iterable[Mapping[str, Any]]) -> None:
        self.beginResetModel()
        self._rows = [dict(row) for row in rows]
        self.endResetModel()

    def update_row(self, row: int, values: Mapping[str, Any]) -> bool:
        if not 0 <= row < len(self._rows):
            return False
        self._rows[row].update(values)
        top_left = self.index(row, 0)
        self.dataChanged.emit(top_left, top_left, list(self._role_numbers.keys()))
        return True

    def append_row(self, row: Mapping[str, Any]) -> None:
        insert_at = len(self._rows)
        self.beginInsertRows(QModelIndex(), insert_at, insert_at)
        self._rows.append(dict(row))
        self.endInsertRows()

    def clear(self) -> None:
        self.replace_rows([])
