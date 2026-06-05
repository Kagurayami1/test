from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WeldTask:
    seam_id: str
    selected: bool
    status: str
    process_no: str
