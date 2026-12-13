"""A SYNTHETIC fast-logger trace for tests and the demo. It is not a recording of any battery or truck.

The file shapes follow docs/research/PICOSCOPE-CSV-FORMATS.md, which could not verify a real export,
so these are shapes the importer is documented to accept, not proof that a real PicoScope file imports.
"""
from __future__ import annotations

from math import cos, exp
from pathlib import Path

RATE_HZ = 1000
START_US = -500_000  # logger time starts before its trigger, like a trigger-relative capture

# name: (delimiter, decimal, time unit, voltage unit, BOM)
VARIANTS = {
    "s_V": (",", ".", "s", "V", False),
    "ms_V": (",", ".", "ms", "V", False),
    "ms_mV": (",", ".", "ms", "mV", False),
    "semicolon_comma": (";", ",", "ms", "mV", False),
    "bom": (",", ".", "ms", "mV", True),
}


def trace(seconds: float = 4.0) -> list[tuple[int, int]]:
    """Deterministic (time in microseconds, millivolts): 12.6 V resting, a short crank dip near 9.0 V, recovery."""
    out = []
    for k in range(int(seconds * RATE_HZ)):
        t = k / RATE_HZ
        mv = 12600 + round(8 * cos(k * 0.7))  # tiny deterministic ripple
        if 1.0 <= t < 1.3:
            mv -= round(3600 * exp(-((t - 1.0) / 0.12) ** 2) + 800 * (1 - (t - 1.0) / 0.3))
        out.append((START_US + k * 1000, mv))
    return out


def write_csv(path: Path, variant: str = "ms_mV", seconds: float = 4.0) -> Path:
    delim, dec, tu, vu, bom = VARIANTS[variant]
    div = {"s": 1e6, "ms": 1e3}[tu]
    digits = {"s": 6, "ms": 3}[tu]
    lines = [delim.join(("Time", "Channel A")), delim.join((f"({tu})", f"({vu})")), ""]
    for t_us, mv in trace(seconds):
        t = f"{t_us / div:.{digits}f}"
        v = f"{mv}" if vu == "mV" else f"{mv / 1000:.3f}"
        lines.append(delim.join((t.replace(".", dec), v.replace(".", dec))))
    Path(path).write_bytes((b"\xef\xbb\xbf" if bom else b"") + "\r\n".join(lines).encode("utf-8") + b"\r\n")
    return Path(path)
