"""Signal registry: every measurement RangerDanger understands, with units and source.

Formulas are the public SAE J1979 Mode $01 scalings.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    name: str
    label: str
    unit: str
    group: str
    source: str
    lo: float
    hi: float
    pid: int | None = None
    size: int = 0
    decode: Callable[[bytes], float] | None = None
    tier: int = 2  # 1 = every poll cycle, 2 = rotating, 3 = slow
    external: bool = False  # imported from a separate logger: never polled, simulated, or stored in `samples`

    def public(self) -> dict:
        return {k: getattr(self, k) for k in ("name", "label", "unit", "group", "source", "lo", "hi",
                                              "external")} | {
            "pid": f"{self.pid:02X}" if self.pid is not None else None
        }


def _pct(b: bytes) -> float:
    return b[0] * 100 / 255


def _trim(b: bytes) -> float:
    return (b[0] - 128) * 100 / 128


def _temp(b: bytes) -> float:
    return b[0] - 40


def _word(b: bytes) -> float:
    return b[0] * 256 + b[1]


def _o2(b: bytes) -> float:
    return b[0] / 200


def _s(name, label, unit, group, lo, hi, pid, size, decode, tier=2) -> Signal:
    return Signal(name, label, unit, group, f"OBD-II Mode $01 PID ${pid:02X}", lo, hi, pid, size, decode, tier)


_ALL = [
    _s("rpm", "Engine RPM", "rpm", "engine", 0, 7000, 0x0C, 2, lambda b: _word(b) / 4, 1),
    _s("speed", "Vehicle speed", "km/h", "driving", 0, 220, 0x0D, 1, lambda b: b[0], 1),
    _s("throttle", "Throttle position", "%", "engine", 0, 100, 0x11, 1, _pct, 1),
    _s("engine_load", "Calculated load", "%", "engine", 0, 100, 0x04, 1, _pct, 1),
    _s("maf", "Mass airflow", "g/s", "engine", 0, 655, 0x10, 2, lambda b: _word(b) / 100, 1),
    _s("coolant_temp", "Coolant temperature", "°C", "engine", -40, 215, 0x05, 1, _temp),
    _s("intake_temp", "Intake air temperature", "°C", "engine", -40, 215, 0x0F, 1, _temp),
    _s("map", "Manifold pressure", "kPa", "engine", 0, 255, 0x0B, 1, lambda b: b[0]),
    _s("timing_advance", "Ignition timing", "° BTDC", "engine", -64, 63.5, 0x0E, 1, lambda b: b[0] / 2 - 64),
    _s("stft1", "Short fuel trim B1", "%", "fuel", -100, 99.2, 0x06, 1, _trim),
    _s("ltft1", "Long fuel trim B1", "%", "fuel", -100, 99.2, 0x07, 1, _trim),
    _s("stft2", "Short fuel trim B2", "%", "fuel", -100, 99.2, 0x08, 1, _trim),
    _s("ltft2", "Long fuel trim B2", "%", "fuel", -100, 99.2, 0x09, 1, _trim),
    _s("o2_b1s1", "O2 upstream B1S1", "V", "fuel", 0, 1.275, 0x14, 2, _o2),
    _s("o2_b1s2", "O2 downstream B1S2", "V", "fuel", 0, 1.275, 0x15, 2, _o2),
    _s("o2_b2s1", "O2 upstream B2S1", "V", "fuel", 0, 1.275, 0x18, 2, _o2),
    _s("o2_b2s2", "O2 downstream B2S2", "V", "fuel", 0, 1.275, 0x19, 2, _o2),
    _s("fuel_status", "Fuel system status", "code", "fuel", 0, 16, 0x03, 2, lambda b: b[0], 3),
    _s("run_time", "Run time (PCM)", "s", "driving", 0, 65535, 0x1F, 2, _word, 3),
    _s("mil_distance", "Distance with MIL on", "km", "emissions", 0, 65535, 0x21, 2, _word, 3),
    _s("fuel_level", "Fuel level", "%", "driving", 0, 100, 0x2F, 1, _pct, 3),
    _s("baro", "Barometric pressure", "kPa", "engine", 0, 255, 0x33, 1, lambda b: b[0], 3),
    _s("module_voltage", "Control module voltage", "V", "electrical", 0, 65.5, 0x42, 2,
       lambda b: _word(b) / 1000),
    _s("ambient_temp", "Ambient temperature", "°C", "engine", -40, 215, 0x46, 1, _temp, 3),
    Signal("adapter_voltage", "Adapter voltage (OBD pin 16)", "V", "electrical",
           "Adapter ATRV reading at the OBD port; not battery terminal voltage", 0, 30),
    # lo/hi is only an instrument plausibility bound for imports, not a diagnostic threshold.
    Signal("logger_voltage", "External logger voltage (battery posts)", "V", "electrical",
           "Imported from a separate fast logger on the battery posts. Not adapter_voltage (OBD pin 16) "
           "and not module_voltage (PCM).", -60, 60, external=True),
    Signal("latency_ms", "Response latency", "ms", "data", "Measured by the collector", 0, 10000),
    Signal("trim_total_1", "Total fuel trim B1", "%", "fuel", "Derived: short trim + long trim, bank 1", -200, 200),
    Signal("trim_total_2", "Total fuel trim B2", "%", "fuel", "Derived: short trim + long trim, bank 2", -200, 200),
    Signal("engine_on_s", "Time since engine start", "s", "driving",
           "Derived: time since RPM first exceeded 400 in this session", 0, 1e6),
]

SIGNALS: dict[str, Signal] = {s.name: s for s in _ALL}
BY_PID: dict[int, Signal] = {s.pid: s for s in _ALL if s.pid is not None}
SUPPORT_PIDS = (0x00, 0x20, 0x40)


def decode(pid: int, data: bytes) -> float:
    """Decode Mode $01 data. Raises ValueError when the length or range is wrong."""
    sig = BY_PID[pid]
    if len(data) != sig.size:
        raise ValueError(f"{sig.name}: expected {sig.size} data bytes, got {len(data)}")
    value = round(float(sig.decode(data)), 3)
    if not sig.lo <= value <= sig.hi:
        raise ValueError(f"{sig.name}: {value} outside {sig.lo}..{sig.hi}")
    return value


def supported_from_bitmap(base: int, data: bytes) -> set[int]:
    """PIDs flagged by a support bitmap ($00, $20, $40...)."""
    if len(data) != 4:
        raise ValueError("support bitmap must be 4 bytes")
    bits = int.from_bytes(data, "big")
    return {base + 1 + i for i in range(32) if bits & (1 << (31 - i))}


def bitmap_for(base: int, pids: set[int]) -> bytes:
    bits = sum(1 << (31 - (p - base - 1)) for p in pids if base < p <= base + 32)
    return bits.to_bytes(4, "big")
