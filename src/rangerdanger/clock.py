"""Real and virtual time. The simulator shares a clock with the collector so a
ten-minute drive can be tested in well under a second."""
from __future__ import annotations

import time


class RealClock:
    def __init__(self) -> None:
        self._t0 = time.monotonic()

    def now(self) -> float:
        return time.monotonic() - self._t0

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)


class SimClock:
    """speed=1 is real time, 10 is ten times faster, 0 means do not wait at all."""

    def __init__(self, speed: float = 0) -> None:
        self.speed = speed
        self._t = 0.0

    def now(self) -> float:
        return self._t

    def sleep(self, seconds: float) -> None:
        if seconds <= 0:
            return
        self._t += seconds
        if self.speed:
            time.sleep(seconds / self.speed)
