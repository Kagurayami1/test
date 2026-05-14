from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SystemStatusItem:
    key: str
    label: str
    value: str
    state: str = "warn"
    tooltip: str = ""


@dataclass(frozen=True, slots=True)
class SystemStatusViewModel:
    items: tuple[SystemStatusItem, ...]

