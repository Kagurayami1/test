from __future__ import annotations

import math
import time
from dataclasses import dataclass
from enum import Enum


class WarmupResult(Enum):
    WAIT = "wait"
    READY = "ready"
    TIMEOUT = "timeout"


@dataclass(slots=True)
class TcpMirrorWarmup:
    """Small state machine for joint warmup before switching to TCP IK."""

    atol_rad: float = 0.025
    ok_ticks_required: int = 3
    timeout_s: float = 4.0
    active: bool = False
    started: float = 0.0
    ok_streak: int = 0

    def start(self) -> None:
        self.active = True
        self.started = time.monotonic()
        self.ok_streak = 0

    def stop(self) -> bool:
        was_active = self.active
        self.active = False
        self.ok_streak = 0
        return was_active

    def tick(
        self,
        *,
        real_joints: tuple[float, ...] | None,
        sim_joints: tuple[float, ...] | None,
    ) -> WarmupResult:
        if not self.active:
            return WarmupResult.WAIT
        if time.monotonic() - self.started > self.timeout_s:
            return WarmupResult.TIMEOUT
        if real_joints is None or sim_joints is None:
            return WarmupResult.WAIT

        n = min(6, len(real_joints), len(sim_joints))
        err_max = 0.0
        for i in range(n):
            diff = real_joints[i] - sim_joints[i]
            err = abs(math.atan2(math.sin(diff), math.cos(diff)))
            err_max = max(err_max, err)

        if err_max <= self.atol_rad:
            self.ok_streak += 1
            if self.ok_streak >= self.ok_ticks_required:
                return WarmupResult.READY
        else:
            self.ok_streak = 0
        return WarmupResult.WAIT

