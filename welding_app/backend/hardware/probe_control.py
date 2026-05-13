"""Suspend periodic **health refresh** or **reconnect** while holding the same SDK session.

主程序默认使用 :mod:`app_runtime` 常驻连接；定时器只读状态（如 TCP），不登出。
若在其它模块里仍要临时独占设备，可在此期间 ``pause``，避免与 ``_enqueue_persistent_connect`` 叠跑。
"""

from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Iterator

_lock = threading.Lock()
_pause_depth = 0


def periodic_hardware_probe_paused() -> bool:
    with _lock:
        return _pause_depth > 0


def pause_periodic_hardware_probe() -> None:
    """Increment pause depth (nested calls supported)."""
    global _pause_depth
    with _lock:
        _pause_depth += 1


def resume_periodic_hardware_probe() -> None:
    """Decrement pause depth."""
    global _pause_depth
    with _lock:
        if _pause_depth > 0:
            _pause_depth -= 1


@contextmanager
def suppress_periodic_hardware_probe() -> Iterator[None]:
    """Pause probe for the wrapped block (always balances even on exceptions)."""
    pause_periodic_hardware_probe()
    try:
        yield
    finally:
        resume_periodic_hardware_probe()
