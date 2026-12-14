"""Serial link for USB adapters and Bluetooth SPP adapters (Windows exposes both as COM ports).

An adapter runs nothing until it receives a carriage return. If it drops the first bytes of a request, "0104"
(engine load) would arrive as "04" (clear codes). So every request is typed without the return, the adapter's echo
is compared with it, and only an exact match is released. Echo therefore stays on.
"""
from __future__ import annotations

import time

import serial
from serial.tools import list_ports

from ..adapters import clean
from ..safety import LinkError, check

BAUD_RATES = (115200, 38400, 9600)
# Limits, all wall-clock: echo wait 1 s, probe reply 2.5 s, 8192 bytes without a prompt.
ECHO_WAIT_S = 1.0
NO_ECHO = ("No echo from the adapter. Unplug it for 10 seconds, plug it back in, and try again; another program "
           "such as FORScan may have left its settings changed.")
# What an adapter prints after ATZ. Clones and vendors differ, so a few names are accepted.
BANNERS = ("ELM", "VLINKER", "STN", "OBDLINK")
# Name hints only; a port is never opened until the user picks it.
HINTS = ("OBDLINK", "SCANTOOL", "VLINK", "VGATE", "ELM327", "OBDII", "FT232", "FTDI", "USB SERIAL", "CH340",
         "CP210", "BLUETOOTH")


def discover() -> list[dict]:
    out = []
    for p in list_ports.comports():
        text = f"{p.description} {p.manufacturer or ''} {p.product or ''}".upper()
        out.append({
            "port": p.device, "description": clean(p.description, 120), "manufacturer": clean(p.manufacturer or "", 80) or None,
            "vid": f"{p.vid:04X}" if p.vid else None, "pid": f"{p.pid:04X}" if p.pid else None,
            "likely_adapter": any(h in text for h in HINTS),
            "kind": "bluetooth" if "BLUETOOTH" in text or "BTHENUM" in (p.hwid or "").upper() else "usb",
        })
    return sorted(out, key=lambda d: (not d["likely_adapter"], d["port"]))


def _error(text: str, quirk: str, retry: bool = True, reason: str | None = None) -> LinkError:
    """A LinkError in plain English. `quirk` names what went wrong for the session log; it never holds reply text."""
    exc = LinkError(text)
    exc.quirk, exc.retry, exc.reason = quirk, retry, reason
    return exc


def _open_failure(port: str, exc: Exception) -> LinkError | None:
    """Plain-English reason when the port itself cannot be opened (retrying other baud rates cannot help)."""
    low = str(exc).lower()
    if isinstance(exc, PermissionError) or any(w in low for w in ("access is denied", "permission", "in use", "busy")):
        return _error(f"{port} is in use by another program (FORScan, another scan tool or a second RangerDanger "
                      "window). Close it, then start again.", "port_busy", retry=False, reason="port_busy")
    if isinstance(exc, FileNotFoundError) or any(w in low for w in ("cannot find", "no such file", "filenotfound")):
        return _error(f"{port} was not found. The adapter may be unplugged or the port number changed. "
                      "Plug it in and pick the port again.", "port_missing")
    return None


class SerialLink:
    synthetic = False

    def __init__(self, port: str, baud: int | None = None) -> None:
        self.description = port
        self._ser = None
        errors, no_echo = [], False
        for rate in (baud,) if baud else BAUD_RATES:
            try:
                self._ser = serial.Serial(port, rate, timeout=0.05, write_timeout=2, exclusive=True)
            except (OSError, ValueError) as exc:  # SerialException is an OSError; so is PermissionError
                if friendly := _open_failure(port, exc):
                    raise friendly from None
                errors.append(f"{rate}: could not open the port")
                continue
            try:
                for _ in range(2):  # noise from another rate can spoil the first try
                    answer = self._probe().upper()
                    if any(b in answer for b in BANNERS):
                        self.baud = rate
                        return
                errors.append(f"{rate}: no ELM327-style answer")
            except (LinkError, OSError) as exc:
                no_echo = no_echo or getattr(exc, "quirk", "") == "no_echo"
                errors.append(f"{rate}: {exc}")
            self.close()
        if no_echo:  # the adapter does not echo: nothing may be sent, not even the carriage return of ATZ
            raise _error(NO_ECHO, "no_adapter")
        raise _error(f"No adapter answered on {port}. Check that it is plugged in and its light is on, and that "
                     f"no other program is using it. Details: {'; '.join(errors)}", "no_adapter")

    def _probe(self) -> str:
        """Reset the adapter. Its echo is verified like any request: a stub left in the adapter's line buffer by an
        aborted request must never be completed by a carriage return we cannot show was meant for ATZ."""
        try:
            return self._run("ATZ", 2.5)
        except LinkError as exc:
            if getattr(exc, "quirk", "") == "timeout" and self._ser is not None:
                return ""  # it echoed, so the carriage return was ours; it just did not answer
            raise

    def exchange(self, command: str, timeout: float) -> str:
        cmd = check(command)
        try:
            return self._run(cmd, timeout)
        except OSError:  # whatever went wrong, the exchange is over: close so no half-sent request can linger
            self.close()
            raise

    def _await_echo(self, command: str) -> bytes:
        echo, deadline = b"", time.monotonic() + ECHO_WAIT_S
        while len(echo) < len(command) and time.monotonic() < deadline:
            echo += self._ser.read(len(command) - len(echo))
        return echo

    def _run(self, command: str, timeout: float) -> str:
        if self._ser is None:
            raise _error("The adapter port is closed.", "port_closed")
        try:
            self._ser.reset_input_buffer()
            self._ser.write(command.encode("ascii"))
            echo = self._await_echo(command)
            if not echo and command == "ATZ":
                raise _error(NO_ECHO, "no_echo")
            if echo != command.encode("ascii"):  # exact echo or nothing is released
                raise _error(f"The adapter did not repeat {command} back correctly ({len(echo)} of {len(command)} "
                             "characters), so nothing was sent to the truck. Reconnecting.", "echo_mismatch")
            self._ser.write(b"\r")
            buf = b""
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                buf += self._ser.read(self._ser.in_waiting or 1)
                if b">" in buf:
                    text = buf.split(b">")[0].decode("ascii", "replace")
                    lines = [ln for ln in text.replace("\r", "\n").split("\n") if ln.strip()]
                    return "\n".join(ln for ln in lines if ln.replace(" ", "").upper() != command)
                if len(buf) > 8192:
                    raise _error("The adapter sent too much data without finishing its answer. Reconnecting.", "overflow")
        except LinkError:
            raise
        except OSError as exc:
            raise _error("Lost contact with the adapter (USB cable pulled, Bluetooth dropped or the port vanished). "
                         "Plug it back in; RangerDanger will try to reconnect.", "link_lost") from exc
        raise _error(f"The adapter did not answer {command} within {timeout:g} s. Reconnecting.", "timeout")

    def close(self) -> None:
        if self._ser is not None:
            ser, self._ser = self._ser, None
            try:
                ser.close()
            except OSError:
                pass
