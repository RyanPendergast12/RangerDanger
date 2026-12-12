"""The read-only gate. Every byte sent to an adapter passes through GuardedTransport.send.

This is an allowlist: a request that is not listed here cannot reach the vehicle, no matter
what the UI, API, MCP server, a rule or an AI model asks for. There is no override switch.
"""
from __future__ import annotations

import re
import threading
from collections.abc import Callable
from typing import Protocol

from .protocol.signals import BY_PID, SUPPORT_PIDS

# Adapter-local commands. None of these put a message on the vehicle bus except as noted.
# Deliberately absent: ATSH (custom headers), ATMA (monitor), ATBI, ATPP/ATSP (write adapter EEPROM), ATWM, STPX,
# ATTP0 (automatic search would transmit on the airbag/ABS line), ATE0 (echo is needed to verify requests).
ADAPTER_COMMANDS = frozenset({
    "ATZ", "ATWS", "ATD", "ATI", "AT@1", "ATM0", "ATL0", "ATS0", "ATS1", "ATH1", "ATAT1", "ATAL",
    "ATTP1", "ATDP", "ATDPN", "ATRV", "ATPC", "ATST32", "ATST64", "STI", "STDI",
})

# J1979 read services only. Absent: $04 clear codes, $05, $08 actuator control, and every
# manufacturer/UDS service ($10, $11, $14, $22, $27, $2E, $2F, $31, $34-$37, $3E ...).
_PIDS = {1: set(BY_PID) | set(SUPPORT_PIDS) | {0x01, 0x13, 0x1C, 0x1D}}
_PIDS[2] = {0x02} | set(BY_PID) | {0x00}
_PIDS[9] = {0x00, 0x02, 0x04, 0x06}
_PLAIN = re.compile(r"^(03|07|0A)$")
_PID_REQ = re.compile(r"^(01|09)([0-9A-F]{2})$")
_FREEZE = re.compile(r"^02([0-9A-F]{2})00$")
_MODE6 = re.compile(r"^06([0-9A-F]{2})$")


class ProhibitedCommand(PermissionError):
    pass


def check(command: str) -> str:
    """Return the normalised command, or raise ProhibitedCommand."""
    if not isinstance(command, str) or not command.isascii() or len(command) > 16:
        raise ProhibitedCommand("command is not short ASCII text")
    if any(ord(c) < 32 for c in command):
        raise ProhibitedCommand("control characters are not allowed")  # blocks "0100\r04" smuggling
    cmd = command.replace(" ", "").upper()
    if cmd in ADAPTER_COMMANDS or _PLAIN.match(cmd) or _MODE6.match(cmd):
        return cmd
    if (m := _PID_REQ.match(cmd)) and int(m[2], 16) in _PIDS[int(m[1], 16)]:
        return cmd
    if (m := _FREEZE.match(cmd)) and int(m[1], 16) in _PIDS[2]:
        return cmd
    raise ProhibitedCommand(f"{cmd!r} is not on the read-only allowlist")


class LinkError(OSError):
    """The adapter link dropped or timed out."""


class Link(Protocol):
    """Raw bytes to an adapter. Only GuardedTransport may hold one."""

    description: str
    synthetic: bool

    def exchange(self, command: str, timeout: float) -> str: ...
    def close(self) -> None: ...


class GuardedTransport:
    MIN_INTERVAL_FLOOR = 0.02  # seconds; settings may slow polling down but never go below this

    def __init__(self, link: Link, clock, min_interval: float = 0.05,
                 audit: Callable[[str, str], None] | None = None) -> None:
        self.__link = link
        self._clock = clock
        self._min = max(min_interval, self.MIN_INTERVAL_FLOOR)
        self._last = -1e9
        self._audit = audit or (lambda kind, detail: None)
        self._lock = threading.Lock()
        self.synthetic = link.synthetic
        self.description = link.description

    def send(self, command: str, timeout: float = 2.0) -> tuple[str, float]:
        """Send one allowlisted command. Returns (reply text, latency in ms)."""
        try:
            cmd = check(command)
        except ProhibitedCommand as exc:
            self._audit("command_rejected", str(exc))
            raise
        with self._lock:
            self._clock.sleep(self._min - (self._clock.now() - self._last))
            start = self._clock.now()
            try:
                reply = self.__link.exchange(cmd, min(timeout, 10.0))
            finally:
                self._last = start  # spacing is measured start to start
            return reply, round((self._clock.now() - start) * 1000, 1)

    def close(self) -> None:
        self.__link.close()
