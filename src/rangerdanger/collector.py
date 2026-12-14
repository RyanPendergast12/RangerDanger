"""Polls one vehicle through the guarded transport. Identical code path for hardware and simulator."""
from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Protocol

from . import adapters
from .protocol import obd, signals
from .protocol.signals import BY_PID
from .safety import GuardedTransport, LinkError

DTC_EVERY_S = 30
READINESS_EVERY_S = 60
MAX_RECONNECTS = 5
MAX_SILENT_REPLIES = 25  # consecutive failures before the bus is considered unreliable
ENGINE_OFF_LIMIT_S = 600  # stop polling rather than drain the battery
ERROR_BACKOFF_S = .2
STABLE_S = 60  # a connection that polled this long before dropping earns a fresh reconnect budget

# Fixed wording for the session log. Never built from adapter text, so a VIN or garbage cannot leak into it.
QUIRK_TEXT = {
    "no_data": "The vehicle did not answer this request.",
    "unable_to_connect": "The adapter could not reach the vehicle on J1850 PWM.",
    "bus_error": "The adapter reported a bus error.",
    "data_error": "The adapter reported damaged data.",
    "buffer_full": "The adapter's buffer overflowed, so replies may be missing.",
    "low_voltage_reset": "The adapter restarted (low voltage); its settings were reapplied.",
    "adapter_reset": "The adapter restarted and printed its startup banner; its settings were reapplied.",
    "unknown_command": "The adapter did not understand the request.",
    "adapter_error": "The adapter reported an error.",
    "malformed": "The reply was not valid data.",
    "checksum": "The reply failed its checksum.",
    "empty": "The reply was empty.",
    "unexpected_reply": "The reply answered a different request.",
    "unsupported_command": "The adapter does not support this setup command and was used without it.",
    "st_unsupported": "The adapter is not an OBDLink/STN type; its extra commands were skipped.",
    "searching": "The adapter started an automatic protocol search, which is never allowed. Stopped.",
    "auto_protocol": "The adapter is in automatic protocol mode, which is never allowed. Stopped.",
    "bus_init": "The adapter tried to start another protocol (BUS INIT). Stopped.",
    "no_vehicle_power": "The adapter sees almost no voltage from the truck.",
    "invalid_value": "A reply decoded to an impossible value and was dropped.",
    "no_pwm": "The adapter did not accept J1850 PWM. It cannot be used on this truck.",
    "no_echo": "The adapter does not echo what it is sent, so nothing was sent. Unplug it for 10 s and retry.",
    "echo_mismatch": "The adapter's echo was missing or wrong; the request was not sent. Reconnecting.",
    "timeout": "The adapter stopped answering. Reconnecting.",
    "link_lost": "Contact with the adapter was lost. Reconnecting.",
    "overflow": "The adapter sent too much data. Reconnecting.",
    "no_adapter": "No adapter answered on the port.",
    "port_busy": "Another program is using the port.",
    "port_missing": "The port was not found.",
    "wrong_protocol": "The adapter reports a protocol other than J1850 PWM. Stopped.",
}


class Sink(Protocol):
    def sample(self, t: float, signal: str, value: float) -> None: ...
    def frame(self, t: float, request: str, response: str, latency_ms: float) -> None: ...
    def event(self, t: float, kind: str, data: dict) -> None: ...
    def connected(self, info: dict) -> None: ...
    def tick(self, t: float) -> None: ...


class _Stopped(Exception):
    """The user asked to stop."""


def _terminal(text: str, reason: str, quirk: str, request: str | None = None) -> LinkError:
    """A failure that a reconnect cannot fix or that must not be retried: the session ends with `reason`."""
    exc = LinkError(text)
    exc.quirk, exc.retry, exc.reason, exc.request = quirk, False, reason, request
    return exc


def _failure(text: str, quirk: str, request: str | None) -> LinkError:
    exc = LinkError(text)
    exc.quirk, exc.request = quirk, request
    return exc


_clean = adapters.clean  # printable characters only, capped


class Collector:
    def __init__(self, open_transport: Callable[[], GuardedTransport], clock, sink: Sink,
                 stop: threading.Event | None = None, read_vin: bool = True, usb_hint: dict | None = None) -> None:
        self.open_transport, self.clock, self.sink = open_transport, clock, sink
        self.stop = stop or threading.Event()
        self.read_vin = read_vin
        self.usb_hint = usb_hint  # {"vid", "pid"} of the port from the port list: a hint, never an identity
        self.last_voltage: float | None = None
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
        self._quirks: set[tuple[str, str | None]] = set()
        self._trims: dict[str, tuple[float, float]] = {}

    # -- requests
    def _ask(self, cmd: str, timeout: float = 2.0) -> str:
        if self.stop.is_set():
            raise _Stopped
        reply, latency = self.link.send(cmd, timeout)
        self.sink.frame(self.clock.now(), cmd, "(VIN reply redacted)" if cmd == "0902" else reply, latency)
        compact = reply.replace(" ", "").upper()
        # The protocol is forced to J1850 PWM. A search or an ISO init means the adapter is not doing that, and a
        # retry would repeat it on the truck's other buses. obd.clean_lines would hide it, so check the raw text.
        for word, quirk in (("SEARCHING", "searching"), ("BUSINIT", "bus_init")):
            if word in compact:
                self._quirk(quirk, cmd)
                raise _terminal("The adapter started looking for another protocol on its own, which is never "
                                "allowed here. Stopped without sending more. Check the adapter's settings.",
                                "adapter_unsafe", quirk, cmd)
        if not cmd.startswith(("AT", "ST")):
            self.sink.sample(self.clock.now(), "latency_ms", latency)
        return reply

    def _quirk(self, quirk: str, request: str | None) -> None:
        """Tell the session why data is missing. Once per quirk and request per connection; no reply text."""
        if (quirk, request) not in self._quirks:
            self._quirks.add((quirk, request))
            self.sink.event(self.clock.now(), "adapter_quirk",
                            {"quirk": quirk, "request": request, "explanation": QUIRK_TEXT.get(quirk, quirk)})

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
                detail = exc.kind if cmd.startswith("09") else str(exc)[:80]  # a damaged VIN line is not logged
                self.sink.event(self.clock.now(), "comm_error", {"request": cmd, "kind": exc.kind, "detail": detail})
                self.clock.sleep(ERROR_BACKOFF_S)
            banner = any(w in str(exc).upper() for w in ("ELM327", "VLINKER", "STN", "OBDLINK"))
            if expected or exc.kind != "no_data":
                self._quirk("adapter_reset" if banner else exc.kind, cmd)
            if exc.kind == "low_voltage_reset" or banner:
                # The adapter rebooted and forgot its settings (headers off, echo on).
                self.sink.event(self.clock.now(), "adapter_reset", {"request": cmd})
                self._init_adapter()
                if self.protocol == "1":
                    self._set_protocol()
            return None

    # -- connection
    def connect(self) -> None:
        self._quirks.clear()
        self.link = self.open_transport()
        self._ask("ATZ", 5)
        self._init_adapter()
        identity = _clean(self._ask("ATI"))
        at1 = _clean(self._ask("AT@1"))
        sti = self._ask("STI").strip()
        stn = sti if sti.upper().startswith("STN") else None  # "?" or anything else: not an OBDLink/STN adapter
        if stn is None:
            self._quirk("st_unsupported", "STI")
        who = adapters.identify_adapter(ati=identity, at1=at1, sti=sti, usb=self.usb_hint)
        self.sink.event(self.clock.now(), "adapter_identity", who)  # also kept when the connection later fails
        self._set_protocol()  # J1850 PWM first; "try" does not write the adapter EEPROM
        self.protocol = "1"
        # Asked before the first Mode 01 request: an "A" prefix (automatic mode) is visible without putting anything
        # on the truck's bus, whereas the first request from an auto-mode adapter would start a search.
        number = self._ask("ATDPN").strip().upper()
        if number.startswith("A"):  # "A1" means automatic mode, not the forced protocol 1
            self._quirk("auto_protocol", "ATDPN")
            raise _terminal("The adapter reports automatic protocol mode, which is never allowed here. Stopped "
                            "without sending more requests.", "adapter_unsafe", "auto_protocol", "ATDPN")
        try:
            self._obd("0100", 10)
        except obd.ProtocolError as exc:
            volts = self._voltage()
            if volts is not None and volts < 6:  # USB adapters answer on USB power alone
                raise _failure(f"the adapter works but sees only {volts:.1f} V from the truck; "
                               "check that it is seated in the OBD port", "no_vehicle_power", "0100") from None
            # No automatic protocol search: it would transmit on the airbag/ABS line and the cluster's CAN bus.
            raise _failure(f"the truck did not answer on J1850 PWM ({exc}); check that the key is ON",
                           exc.kind, "0100") from None
        protocol_name = _clean(self._ask("ATDP"))
        if number and number[0] != "1":  # anything but J1850 PWM (protocol 1) is the gating failure
            self._quirk("wrong_protocol", "ATDPN")
            raise _terminal("The adapter reports a protocol other than J1850 PWM. Stopped without sending more "
                            "requests.", "adapter_unsafe", "wrong_protocol", "ATDPN")
        self.protocol = number[:1] or "0"
        if not self.supported:
            self._discover()
            self.caps["adapter"] = who | {"identity": identity, "stn": stn, "protocol_number": self.protocol,
                                          "protocol_name": protocol_name, "atrv_v": self.last_voltage,
                                          "link": self.link.description}
        self.sink.connected(self.caps)

    def _init_adapter(self) -> None:
        for cmd in ("ATM0", "ATL0", "ATS1", "ATH1", "ATAT1"):
            if "?" not in self._ask(cmd):  # "?" is the ELM327 answer for a command it does not know
                continue
            if cmd in ("ATM0", "ATH1"):  # without memory-off or headers the session is not safe or parseable
                self._quirk("unsupported_command", cmd)
                raise _terminal(f"The adapter did not accept the setup command {cmd}. It is not compatible; "
                                "no requests were sent to the truck.", "adapter_unsafe", "unsupported_command", cmd)
            self._quirk("unsupported_command", cmd)  # cosmetic settings: carry on without them

    def _set_protocol(self) -> None:
        if "?" in self._ask("ATTP1"):
            self._quirk("no_pwm", "ATTP1")
            raise _terminal("The adapter did not accept J1850 PWM (ATTP1), so it cannot talk to this truck. "
                            "Use an adapter that lists J1850 PWM.", "adapter_unsafe", "no_pwm", "ATTP1")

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
        self.last_voltage = v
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
            self._quirk("invalid_value", f"01{pid:02X}")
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
        attempts, connected_at = 0, None
        try:
            while True:
                try:
                    connected_at = None
                    self.connect()
                    connected_at = self.clock.now()
                    if attempts:  # only drops that recover count as intermittent; a key-off never comes back
                        self.sink.event(self.clock.now(), "reconnected", {"attempts": attempts})
                    return self._poll(duration)
                except (LinkError, obd.ProtocolError) as exc:
                    t = self.clock.now()
                    if connected_at is not None and t - connected_at >= STABLE_S:
                        attempts = 0  # it worked for a while; a flapping adapter that never does gets no fresh budget
                    attempts += 1
                    if quirk := getattr(exc, "quirk", None):
                        self._quirk(quirk, getattr(exc, "request", None))
                    self.sink.event(t, "disconnect", {"detail": str(exc)[:300], "attempt": attempts})
                    self.sink.tick(t)
                    self._close()
                    if getattr(exc, "retry", True) is False:
                        return getattr(exc, "reason", "error")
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
