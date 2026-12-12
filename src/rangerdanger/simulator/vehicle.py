"""Synthetic 2004 Ranger: a small deterministic engine model plus an ELM327 text front end.

This is a plausibility model for testing software. It is not a calibrated model of any real engine.
"""
from __future__ import annotations

import math
import random

from ..protocol import obd
from ..protocol.signals import BY_PID, bitmap_for
from ..safety import LinkError
from .scenarios import Scenario

# The set research expects on the 4.0L (docs/research/VEHICLE-COMPATIBILITY.md): no $1F, $21 or $42.
# What the real truck supports is discovered at connection time.
DEFAULT_PIDS = {0x01, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x13, 0x14,
                0x15, 0x18, 0x19, 0x1C}
FEW_PIDS = {0x01, 0x04, 0x05, 0x0C, 0x0D, 0x11, 0x1C}
MONITORS = ("catalyst", "evap", "o2_sensor", "o2_heater", "egr")
SYNTHETIC_VIN = "1FTZR45E04PA00000"  # made up for testing; not a real vehicle
STEP = 0.1
CRANK_AT, RUN_AT = 10.0, 11.2
# (seconds, target km/h), repeated
DRIVE = [(25, 0), (20, 45), (25, 50), (12, 0), (20, 60), (60, 88), (15, 40), (20, 0)]


class Vehicle:
    def __init__(self, scenario: Scenario, seed: int = 1) -> None:
        self.s = scenario
        self.rng = random.Random(f"{scenario.id}:{seed}")
        self.t = 0.0
        self.coolant = scenario.start_coolant
        self.iat = scenario.ambient + (10 if scenario.start_coolant > 60 else 0)
        self.speed = self.rpm = self.throttle = self.load = self.maf = 0.0
        self.volts = 12.5
        self.stft = [0.0, 0.0]
        self.ltft = [1.2, 0.8]
        self.o2up = [0.45, 0.45]
        self.o2down = [0.65, 0.66]
        self.phase = [0.0, 1.0]
        self.dip_until = 0.0
        self.freeze: tuple[str, dict[int, bytes]] | None = None

    def fault(self, kind: str):
        for f in self.s.faults:
            if f.kind == kind and f.start <= self.t < f.end:
                return f
        return None

    @property
    def running(self) -> bool:
        return self.s.drive != "koeo" and self.t >= RUN_AT and not self.fault("stall")

    def advance(self, t: float) -> None:
        while self.t + STEP <= t:
            self.t += STEP
            self._step()

    def _target_speed(self) -> float:
        if self.s.drive != "drive" or self.t < 20:
            return 0
        pos = (self.t - 20) % sum(d for d, _ in DRIVE)
        for dur, v in DRIVE:
            if pos < dur:
                return v
            pos -= dur
        return 0

    def _step(self) -> None:
        n = self.rng.gauss
        f = self.fault
        cranking = self.s.drive != "koeo" and CRANK_AT <= self.t < RUN_AT + (1.5 if f("low_battery") else 0)
        if cranking:
            self.rpm, self.volts = 190 + n(0, 12), (8.4 if f("low_battery") else 10.4) + n(0, .15)
            return
        if not self.running:
            self.volts = (11.5 if f("low_battery") else 12.5) + n(0, .02)
            self.rpm = 0
        else:
            self._run(n, f)
        if f("dips"):
            if self.t > self.dip_until and self.rng.random() < STEP / 22:
                self.dip_until = self.t + self.rng.uniform(1.0, 3.5)
            if self.t < self.dip_until:
                self.volts = 9.0 + self.rng.uniform(0, 1.6)
        for at, code, _ in self.s.dtcs:
            if self.freeze is None and self.t >= at and code != "P1000":
                self.freeze = (code, {p: self._encode(p) for p in (0x04, 0x05, 0x06, 0x07, 0x0C, 0x0D)})

    def _run(self, n, f) -> None:
        target = self._target_speed()
        accel = max(-2.2, min(1.4, (target - self.speed) * .25))
        self.speed = max(0.0, self.speed + accel * 3.6 * STEP)
        warm = min(1.0, max(0.0, (self.coolant + 10) / 85))
        idle = 850 + (1 - warm) * 400
        if self.speed > 3:
            gear = 115 if self.speed < 20 else 62 if self.speed < 42 else 40 if self.speed < 70 else 25
            goal = max(idle, self.speed * gear)
            self.throttle += (17 + max(0, accel) * 14 + self.speed * .06 - self.throttle) * .3
        else:
            goal = idle
            self.throttle += (14.5 - self.throttle) * .3
        self.rpm += (goal - self.rpm) * .25 + n(0, 70 if f("misfire") and self.speed < 3 else 5)
        load_goal = 17 + (1 - warm) * 8 + (self.speed > 3) * (8 + max(0, accel) * 34 + self.speed * .14)
        self.load += (load_goal - self.load) * .3 + n(0, .3)
        self.maf = max(0.5, self.rpm * self.load / 100 * 4.0 / 120 * 1.18 * .85) + n(0, .05)

        heat = .22 + self.load * .004
        if f("overheat"):
            self.coolant += .11 * STEP * (1 if self.coolant < 128 else 0)
        elif f("thermostat"):
            self.coolant += (62 - self.coolant) * .004 * STEP
        elif self.coolant < 88:
            self.coolant += heat * STEP
        else:
            self.coolant += (90 - self.coolant) * .05 * STEP + n(0, .01)
        self.iat += ((self.s.ambient + (6 if self.speed > 20 else 18)) - self.iat) * .01 * STEP

        if f("no_charge"):
            self.volts += (11.7 - self.volts) * .015 * STEP * 4 + n(0, .01)
        elif f("overcharge"):
            self.volts += (15.6 - self.volts) * .1 * STEP + n(0, .01)
        else:
            self.volts += (14.1 - .2 * warm - self.volts) * .5 * STEP + n(0, .015)

        # Required correction (%) splits into slow long-term and fast short-term trims.
        cruise = min(1.0, self.maf / 22)
        need = 1.0
        if f("vacuum_leak"):
            need = 30 * (1 - cruise) ** 2 + 3
        elif f("fuel_delivery"):
            need = 2 + 24 * cruise ** 2
        elif f("rich"):
            need = -24.0
        closed = self.coolant > 35 and self.t > RUN_AT + 8
        base_need = need
        for b in (0, 1):
            need = base_need + (18 if b == 0 and f("bank1_lean") else 0)
            self.phase[b] += (4.6 + .25 * b) * STEP + n(0, .25)  # drifting phase: real switching is not periodic
            if not closed:
                self.stft[b] = 0.0
                self.o2up[b] += (.75 - self.o2up[b]) * .05
                continue
            self.ltft[b] = max(-25, min(25, self.ltft[b] + (need * .7 - self.ltft[b]) * .02 * STEP * 4))
            ripple = 2.0 * math.sin(self.t * (4.1 + .3 * b))
            self.stft[b] = max(-25, min(25, need - self.ltft[b] + ripple + n(0, .4)))
            swing = math.sin(self.phase[b])
            self.o2up[b] = min(.95, max(.05, .45 + .42 * math.tanh(2.2 * swing) + n(0, .015)))
            if f("catalyst") and b == 0:
                self.o2down[b] = min(.95, max(.05, self.o2up[b] * .9 + .04))
            else:
                self.o2down[b] = .66 + .03 * math.sin(self.t * .05 + b) + n(0, .004)
        if f("o2_flat"):
            self.o2up[0] = .12 + n(0, .003)

    def _encode(self, pid: int) -> bytes:
        def byte(x: float) -> bytes:
            return bytes([max(0, min(255, round(x)))])

        def word(x: float) -> bytes:
            return max(0, min(65535, round(x))).to_bytes(2, "big")

        def trim(x: float) -> bytes:
            return byte(x * 1.28 + 128)

        f = self.fault
        closed = self.coolant > 35 and self.t > RUN_AT + 8
        match pid:
            case 0x03: return bytes([2 if closed else 1, 2 if closed else 1])
            case 0x04: return byte(self.load * 2.55)
            case 0x05: return byte(0 if f("ect_open") else self.coolant + 40)
            case 0x06: return trim(self.stft[0])
            case 0x07: return trim(self.ltft[0])
            case 0x08: return trim(self.stft[1])
            case 0x09: return trim(self.ltft[1])
            case 0x0C: return word(self.rpm * 4)
            case 0x0D: return byte(0 if f("vss_dead") else self.speed)
            case 0x0E: return byte((12 + self.rpm / 160 + self.rng.gauss(0, .4) + 64) * 2)
            case 0x0F: return byte(self.iat + 40)
            case 0x10: return word(0 if f("maf_zero") else self.maf * 100)
            case 0x11: return byte((72 if f("tps_high") else self.throttle) * 2.55)
            case 0x13: return b"\x33"
            case 0x14: return byte(self.o2up[0] * 200) + trim(self.stft[0])
            case 0x15: return byte(self.o2down[0] * 200) + b"\xff"
            case 0x18: return byte(self.o2up[1] * 200) + trim(self.stft[1])
            case 0x19: return byte(self.o2down[1] * 200) + b"\xff"
            case 0x1C: return b"\x01"
            case 0x1F: return word(max(0, self.t - RUN_AT) if self.running else 0)
            case 0x21: return word(0)
        raise KeyError(pid)

    def codes(self, state: str) -> list[str]:
        return [c for at, c, st in self.s.dtcs if st == state and self.t >= at]


class SimulatedLink:
    """Behaves like an ELM327-style adapter plugged into the synthetic truck."""

    synthetic = True

    def __init__(self, scenario: Scenario, clock, seed: int = 1) -> None:
        self.description = f"simulator:{scenario.id}"
        self.car = Vehicle(scenario, seed)
        self.clock = clock
        self.rng = random.Random(f"link:{scenario.id}:{seed}")
        self.pids = FEW_PIDS if any(f.kind == "few_pids" for f in scenario.faults) else DEFAULT_PIDS

    def exchange(self, command: str, timeout: float) -> str:
        f = self.car.fault
        self.car.advance(self.clock.now())
        if f("disconnect"):
            self.clock.sleep(timeout)
            raise LinkError("simulated adapter disconnect")
        if command.startswith(("AT", "ST")):
            self.clock.sleep(.02)
            return self._adapter(command)
        latency = .075 + self.rng.random() * .03
        if f("slow"):
            latency = .85 + self.rng.random() * .2
        self.clock.sleep(latency)
        self.car.advance(self.clock.now())
        if f("dips") and self.car.t < self.car.dip_until:
            return self.rng.choice(["LV RESET", "NO DATA", "NO DATA"])
        if f("no_data") and command in ("0105", "0110"):
            return "NO DATA"
        reply = self._obd(command)
        corrupt = f("corrupt")
        if corrupt and self.rng.random() < corrupt.level and reply != "NO DATA":
            i = self.rng.randrange(len(reply))
            return self.rng.choice([reply[:i] + "?" + reply[i + 1:], reply[: max(4, i)], "DATA ERROR",
                                    reply[:-2] + "00"])
        return reply

    def close(self) -> None:
        """Nothing to release."""

    def _adapter(self, command: str) -> str:
        match command:
            case "ATZ" | "ATWS" | "ATI": return "ELM327 v1.4b"
            case "STI": return "STN0000 v0.0.0 (RangerDanger simulator)"
            case "STDI": return "RangerDanger simulated adapter"
            case "AT@1": return "RangerDanger simulated adapter"
            case "ATRV": return f"{self.car.volts:.1f}V"
            case "ATDPN": return "1"
            case "ATDP": return "SAE J1850 PWM"
        return "OK"

    @staticmethod
    def _frame(*data: int) -> str:
        raw = bytes([0x41, 0x6B, 0x10, *data])
        return (raw + bytes([obd.crc8_j1850(raw)])).hex(" ").upper()

    def _obd(self, cmd: str) -> str:
        car = self.car
        mode = int(cmd[:2], 16)
        pid = int(cmd[2:4], 16) if len(cmd) > 2 else 0
        if mode == 1:
            if pid in (0x00, 0x20, 0x40):
                have = set(self.pids) | ({0x20} if any(p > 0x20 for p in self.pids) else set())
                if pid and pid not in have:
                    return "NO DATA"
                return self._frame(0x41, pid, *bitmap_for(pid, have))
            if pid not in self.pids:
                return "NO DATA"
            if pid == 0x01:
                stored = car.codes("stored")
                mons = {"misfire": "complete", "fuel_system": "complete", "components": "complete"}
                mons |= {m: "incomplete" if m in car.s.incomplete else "complete" for m in MONITORS}
                mil = any(c != "P1000" for c in stored)
                return self._frame(0x41, 1, *obd.encode_readiness(mil, len(stored), mons))
            return self._frame(0x41, pid, *car._encode(pid))
        if mode == 2:
            if car.freeze is None:
                return self._frame(0x42, 2, 0, 0, 0) if pid == 2 else "NO DATA"
            code, snap = car.freeze
            if pid == 2:
                return self._frame(0x42, 2, 0, *obd.encode_dtc(code))
            return self._frame(0x42, pid, 0, *snap[pid]) if pid in snap else "NO DATA"
        if mode in (3, 7):
            codes = car.codes("stored" if mode == 3 else "pending")
            lines = []
            for i in range(0, max(1, len(codes)), 3):
                body = b"".join(obd.encode_dtc(c) for c in codes[i:i + 3]).ljust(6, b"\x00")
                lines.append(self._frame(mode + 0x40, *body))
            return "\n".join(lines)
        if mode == 6:
            tests = {0x01: (0x11, 5200, 9000), 0x10: (0x11, 180 if car.s.id == "catalyst_weak" else 40, 120)}
            if pid == 0:
                return self._frame(0x46, 0, 0xFF, *bitmap_for(0, set(tests)))
            if pid not in tests:
                return "NO DATA"
            cid, value, limit = tests[pid]
            return self._frame(0x46, pid, cid, *value.to_bytes(2, "big"), *limit.to_bytes(2, "big"))
        if mode == 9 and pid == 2:
            padded = SYNTHETIC_VIN.encode().rjust(20, b"\x00")
            return "\n".join(self._frame(0x49, 2, i + 1, *padded[i * 4:i * 4 + 4]) for i in range(5))
        return "NO DATA"


assert all(p in BY_PID or p in (0x01, 0x13, 0x1C) for p in DEFAULT_PIDS)
