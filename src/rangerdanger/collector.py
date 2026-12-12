"""Polls one vehicle through the guarded transport. Identical code path for hardware and simulator."""
from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Protocol

from .protocol import obd, signals
from .protocol.signals import BY_PID
from .safety import GuardedTransport, LinkError

DTC_EVERY_S = 30
READINESS_EVERY_S = 60
MAX_RECONNECTS = 5
MAX_SILENT_REPLIES = 25  # consecutive failures before the bus is considered unreliable
ENGINE_OFF_LIMIT_S = 600  # stop polling rather than drain the battery
ERROR_BACKOFF_S = .2


class Sink(Protocol):
    def sample(self, t: float, signal: str, value: float) -> None: ...
    def frame(self, t: float, request: str, response: str, latency_ms: float) -> None: ...
    def event(self, t: float, kind: str, data: dict) -> None: ...
    def connected(self, info: dict) -> None: ...
    def tick(self, t: float) -> None: ...


class _Stopped(Exception):
    """The user asked to stop."""


class Collector:
    def __init__(self, open_transport: Callable[[], GuardedTransport], clock, sink: Sink,
                 stop: threading.Event | None = None, read_vin: bool = True) -> None:
        self.open_transport, self.clock, self.sink = open_transport, clock, sink
        self.stop = stop or threading.Event()
        self.read_vin = read_vin
        self.link: GuardedTransport | None = None
        self.protocol = "1"
        self.supported: set[int] = set()
        self.caps: dict = {}
        self.silent = 0
        self.engine_started: float | None = None
        self.last_running: float | None = None
        self.last_dtc: dict | None = None
        self.stored_count: int | None = None
        self._quiet: dict[int, tuple[int, float]] = {}
        self._trims: dict[str, tuple[float, float]] = {}

    # -- requests
    def _ask(self, cmd: str, timeout: float = 2.0) -> str:
        if self.stop.is_set():
            raise _Stopped
        reply, latency = self.link.send(cmd, timeout)
        self.sink.frame(self.clock.now(), cmd, "(VIN reply redacted)" if cmd == "0902" else reply, latency)
        if not cmd.startswith(("AT", "ST")):
            self.sink.sample(self.clock.now(), "latency_ms", latency)
        return reply

    def _obd(self, cmd: str, timeout: float = 2.0) -> list[tuple[int, bytes]]:
        mode = int(cmd[:2], 16)
        pid = int(cmd[2:4], 16) if len(cmd) >= 4 else None
        return obd.payloads(obd.parse_frames(self._ask(cmd, timeout), self.protocol), mode, pid)

    def _try(self, cmd: str, expected: bool = True):
        """Return payloads or None. Failures become events, never silent 'healthy' values."""
        try:
            out = self._obd(cmd)
            self.silent = 0
            return out
        except obd.ProtocolError as exc:
            if expected:
                self.silent += 1
                self.sink.event(self.clock.now(), "comm_error", {"request": cmd, "kind": exc.kind,
                                                                 "detail": str(exc)[:80]})
                self.clock.sleep(ERROR_BACKOFF_S)
            if exc.kind == "low_voltage_reset" or "ELM327" in str(exc):
                # The adapter rebooted and forgot its settings (headers off, echo on).
                self.sink.event(self.clock.now(), "adapter_reset", {"request": cmd})
                self._init_adapter()
                if self.protocol == "1":
                    self._ask("ATTP1")
            return None

    # -- connection
    def connect(self) -> None:
        self.link = self.open_transport()
        self._ask("ATZ", 5)
        self._init_adapter()
        identity = self._ask("ATI").strip()
        sti = self._ask("STI").strip()
        self._ask("ATTP1")  # J1850 PWM first; "try" does not write the adapter EEPROM
        self.protocol = "1"
        try:
            self._obd("0100", 10)
        except obd.ProtocolError as exc:
            volts = self._voltage()
            if volts is not None and volts < 6:  # USB adapters answer on USB power alone
                raise LinkError(f"the adapter works but sees only {volts:.1f} V from the truck; "
                                "check that it is seated in the OBD port") from None
            # No automatic protocol search: it would transmit on the airbag/ABS line and the cluster's CAN bus.
            raise LinkError(f"the truck did not answer on J1850 PWM ({exc}); check that the key is ON") from None
        number = self._ask("ATDPN").strip().upper().removeprefix("A")
        self.protocol = number[:1] or "0"
        if not self.supported:
            self._discover()
            self.caps["adapter"] = {"identity": identity, "stn": None if "?" in sti else sti,
                                    "protocol_number": self.protocol,
                                    "link": self.link.description}
        self.sink.connected(self.caps)

    def _init_adapter(self) -> None:
        for cmd in ("ATM0", "ATL0", "ATS1", "ATH1", "ATAT1"):
            self._ask(cmd)

    def _discover(self) -> None:
        modules: dict[int, set[str]] = {}
        for base in signals.SUPPORT_PIDS:
            if base and base not in self.supported:
                break
            for _ in range(3):  # a damaged bitmap would hide real signals, so retry
                if (found := self._try(f"01{base:02X}")) is not None:
                    break
            if found is None:
                if base == 0:
                    raise obd.ProtocolError("unable_to_connect", "vehicle did not answer the PID support request")
                break
            for src, data in found:
                try:
                    self.supported |= signals.supported_from_bitmap(base, data)
                except ValueError as exc:
                    raise obd.ProtocolError("malformed", str(exc)) from exc
                modules.setdefault(src, set()).add("Mode $01")
        if 0x1D in self.supported:  # four-bank O2 layout: $16/$17 are bank 2, $18+ mean something else here
            self.supported -= {0x18, 0x19}
        signal_status = {}
        for s in signals.SIGNALS.values():
            if s.pid is not None:
                signal_status[s.name] = "supported" if s.pid in self.supported else "unsupported"
        signal_status["latency_ms"] = "supported"
        signal_status["engine_on_s"] = signal_status["rpm"]
        for bank in "12":
            both = signal_status[f"stft{bank}"] == signal_status[f"ltft{bank}"] == "supported"
            signal_status[f"trim_total_{bank}"] = "supported" if both else "unsupported"
        signal_status["adapter_voltage"] = "supported" if self._voltage() is not None else "unknown"
        services = {"live_data": "supported", "clear_codes": "prohibited", "actuator_tests": "prohibited"}
        for name, cmd in (("stored_codes", "03"), ("pending_codes", "07"), ("permanent_codes", "0A"),
                          ("freeze_frame", "020200"), ("mode06", "0600"), ("vehicle_info", "0902")):
            if cmd == "0902" and not self.read_vin:
                services[name] = "unknown"
                continue
            got = self._try(cmd, expected=False)
            # One unanswered request is not proof of absence, so it is "no answer", not "healthy".
            services[name] = "supported" if got else "no_answer"
            for src, _ in got or []:
                modules.setdefault(src, set()).add(f"Mode ${cmd[:2]}")
            if got and cmd == "0902":
                try:
                    self.caps["vin_masked"] = obd.mask_vin(obd.decode_vin([d for _, d in got]))
                except obd.ProtocolError:
                    services[name] = "unknown"
        self.caps |= {
            "signals": signal_status, "services": services,
            "pids": [f"{p:02X}" for p in sorted(self.supported)],
            "modules": [{"address": f"{a:02X}", "name": "PCM" if a == 0x10 else "Unidentified module",
                         "answers": sorted(m)} for a, m in sorted(modules.items())],
        }
        if 0x13 in self.supported and (got := self._try("0113", expected=False)):
            self.caps["o2_layout"] = got[0][1][:1].hex()  # helps tell the V6 engines apart

    def _voltage(self) -> float | None:
        try:
            v = float(self._ask("ATRV").strip().upper().rstrip("V"))
        except ValueError:
            return None
        if not 0 < v < 30:
            return None
        self.sink.sample(self.clock.now(), "adapter_voltage", v)
        return v

    # -- polling
    def poll_pid(self, pid: int) -> None:
        fails, retry_at = self._quiet.get(pid, (0, 0.0))
        if self.clock.now() < retry_at:
            return
        got = self._try(f"01{pid:02X}")
        if got is None:
            # A single signal that keeps failing is asked again only every 30 s, to spare the bus.
            self._quiet[pid] = (fails + 1, self.clock.now() + 30 if fails >= 4 else 0.0)
            return
        self._quiet.pop(pid, None)
        sig = BY_PID[pid]
        t = self.clock.now()
        try:
            value = signals.decode(pid, got[0][1])
        except ValueError as exc:
            self.sink.event(t, "invalid_value", {"signal": sig.name, "detail": str(exc)})
            return
        self.sink.sample(t, sig.name, value)
        if sig.name == "rpm":
            self._track_engine(t, value)
        elif sig.name[:4] in ("stft", "ltft"):
            self._trims[sig.name] = (t, value)
            other = self._trims.get({"s": "l", "l": "s"}[sig.name[0]] + sig.name[1:])
            if other and t - other[0] < 30:
                self.sink.sample(t, f"trim_total_{sig.name[-1]}", round(value + other[1], 3))

    def _track_engine(self, t: float, rpm: float) -> None:
        if rpm > 400:
            self.last_running = t
            if self.engine_started is None:
                self.engine_started = t
                self.sink.event(t, "engine_started", {})
            self.sink.sample(t, "engine_on_s", t - self.engine_started)
        elif self.engine_started is not None and rpm == 0:
            self.engine_started = None
            self.sink.event(t, "engine_stopped", {})

    def read_codes(self) -> None:
        result = {}
        for state, cmd in (("stored", "03"), ("pending", "07")):
            got = self._try(cmd)
            if got is None:
                if state == "stored" and self.stored_count == 0:
                    got = []  # some modules stay silent when empty; the PCM separately reported a count of 0
                else:
                    return  # unknown is not the same as "no codes"
            result[state] = sorted({c for _, d in got for c in obd.decode_dtc_list(d)})
        if result != self.last_dtc:
            new = set(result["stored"] + result["pending"]) - set(
                (self.last_dtc or {}).get("stored", []) + (self.last_dtc or {}).get("pending", []))
            self.last_dtc = result
            self.sink.event(self.clock.now(), "dtc", result)
            if new - {"P1000"}:
                self.read_freeze_frame()

    def read_freeze_frame(self) -> None:
        got = self._try("020200", expected=False)
        if not got or len(got[0][1]) < 3 or not any(got[0][1][1:3]):
            return
        frame = {"code": obd.decode_dtc(got[0][1][1], got[0][1][2]), "values": {}}
        for pid in (0x04, 0x05, 0x06, 0x07, 0x0C, 0x0D, 0x10, 0x11):
            if pid in self.supported and (r := self._try(f"02{pid:02X}00", expected=False)):
                try:
                    frame["values"][BY_PID[pid].name] = signals.decode(pid, r[0][1][1:])
                except ValueError:
                    continue
        self.sink.event(self.clock.now(), "freeze_frame", frame)

    def read_readiness(self) -> None:
        if 0x01 in self.supported and (got := self._try("0101")):
            try:
                data = obd.decode_readiness(got[0][1])
            except ValueError:
                return
            self.stored_count = data["dtc_count"]
            self.sink.event(self.clock.now(), "readiness", data)

    def read_mode06(self) -> None:
        """On-board monitor results, raw. Read once per connection: they change per drive cycle."""
        if self.caps.get("services", {}).get("mode06") != "supported":
            return
        got = self._try("0600", expected=False)
        if not got or len(got[0][1]) != 5:
            return
        results = []
        for tid in sorted(signals.supported_from_bitmap(0, got[0][1][1:]) - {0x20}):
            for _, data in self._try(f"06{tid:02X}", expected=False) or []:
                if r := obd.decode_mode06(data):
                    results.append({"test": f"{tid:02X}"} | r)
        if results:
            self.sink.event(self.clock.now(), "mode06", {"results": results})

    def run(self, duration: float | None = None) -> str:
        """Poll until stopped. Returns the reason polling ended. The port is always closed on the way out."""
        attempts = 0
        try:
            while True:
                try:
                    self.connect()
                    if attempts:  # only drops that recover count as intermittent; a key-off never comes back
                        self.sink.event(self.clock.now(), "reconnected", {"attempts": attempts})
                    attempts = 0
                    return self._poll(duration)
                except (LinkError, obd.ProtocolError) as exc:
                    attempts += 1
                    t = self.clock.now()
                    self.sink.event(t, "disconnect", {"detail": str(exc)[:200], "attempt": attempts})
                    self.sink.tick(t)
                    self._close()
                    if duration and t >= duration:
                        return "completed"
                    if attempts > MAX_RECONNECTS:
                        return "vehicle_stopped_answering" if self.supported else "never_connected"
                    for _ in range(min(2 ** (attempts - 1), 16) * 2):  # 1, 2, 4... s in stoppable slices
                        if self.stop.is_set():
                            return "stopped"
                        self.clock.sleep(.5)
        except _Stopped:
            return "stopped"
        finally:
            self._close()

    def _poll(self, duration: float | None) -> str:
        fast = [p for p, s in BY_PID.items() if p in self.supported and s.tier == 1]
        slow = [p for p, s in BY_PID.items() if p in self.supported and s.tier == 2]
        rare = [p for p, s in BY_PID.items() if p in self.supported and s.tier == 3]
        next_dtc = next_ready = 0.0
        turn = 0
        self.silent = 0
        # Counts from the first poll, so it also works when RPM never answers.
        self.last_running = self.clock.now() if self.last_running is None else self.last_running
        self.read_mode06()
        while not self.stop.is_set():
            t = self.clock.now()
            if duration and t >= duration:
                return "completed"
            if t - self.last_running > ENGINE_OFF_LIMIT_S:
                return "engine_off_battery_saver"
            if self.silent >= MAX_SILENT_REPLIES:
                raise LinkError(f"{self.silent} consecutive requests without a usable answer")
            if t >= next_ready:
                self.read_readiness()
                next_ready = t + READINESS_EVERY_S
            if t >= next_dtc:
                self.read_codes()
                next_dtc = t + DTC_EVERY_S
            for pid in fast:
                self.poll_pid(pid)
            self._voltage()
            # ponytail: plain round robin for slower signals; weight by rule needs if resolution matters
            for k in range(min(4, len(slow))):
                self.poll_pid(slow[(turn * 4 + k) % len(slow)])
            if rare and turn % 8 == 0:
                self.poll_pid(rare[(turn // 8) % len(rare)])
            turn += 1
            self.sink.tick(self.clock.now())
        return "stopped"

    def _close(self) -> None:
        if self.link is not None:
            try:
                self.link.close()
            finally:
                self.link = None
