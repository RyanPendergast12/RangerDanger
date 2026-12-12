"""Serial link for USB adapters and Bluetooth SPP adapters (Windows exposes both as COM ports)."""
from __future__ import annotations

import time

import serial
from serial.tools import list_ports

from ..safety import LinkError

BAUD_RATES = (115200, 38400, 9600)
# Name hints only; a port is never opened until the user picks it.
HINTS = ("OBDLINK", "SCANTOOL", "VLINK", "VGATE", "ELM327", "OBDII", "FT232", "FTDI", "USB SERIAL", "CH340",
         "CP210", "BLUETOOTH")


def discover() -> list[dict]:
    out = []
    for p in list_ports.comports():
        text = f"{p.description} {p.manufacturer or ''} {p.product or ''}".upper()
        out.append({
            "port": p.device, "description": p.description, "manufacturer": p.manufacturer,
            "vid": f"{p.vid:04X}" if p.vid else None, "pid": f"{p.pid:04X}" if p.pid else None,
            "likely_adapter": any(h in text for h in HINTS),
            "kind": "bluetooth" if "BLUETOOTH" in text or "BTHENUM" in (p.hwid or "").upper() else "usb",
        })
    return sorted(out, key=lambda d: (not d["likely_adapter"], d["port"]))


class SerialLink:
    synthetic = False

    def __init__(self, port: str, baud: int | None = None) -> None:
        self.description = port
        self._ser = None
        errors = []
        for rate in (baud,) if baud else BAUD_RATES:
            try:
                self._ser = serial.Serial(port, rate, timeout=0.05, write_timeout=2)
                if "ELM" in self.exchange("ATI", 2).upper():
                    self.baud = rate
                    return
                errors.append(f"{rate}: no ELM327-style answer")
            except (serial.SerialException, LinkError, ValueError) as exc:
                errors.append(f"{rate}: {exc}")
            self.close()
        raise LinkError(f"No ELM327-compatible adapter answered on {port} ({'; '.join(errors)})")

    def exchange(self, command: str, timeout: float) -> str:
        if self._ser is None:
            raise LinkError("port is closed")
        try:
            self._ser.reset_input_buffer()
            self._ser.write(command.encode("ascii") + b"\r")
            buf = b""
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                buf += self._ser.read(self._ser.in_waiting or 1)
                if b">" in buf:
                    text = buf.split(b">")[0].decode("ascii", "replace")
                    lines = [ln for ln in text.replace("\r", "\n").split("\n") if ln.strip()]
                    return "\n".join(ln for ln in lines if ln.replace(" ", "").upper() != command)
                if len(buf) > 8192:
                    raise LinkError("adapter sent too much data without a prompt")
        except serial.SerialException as exc:
            raise LinkError(str(exc)) from exc
        raise LinkError(f"timeout after {timeout}s waiting for {command}")

    def close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            except serial.SerialException:
                pass
            self._ser = None
