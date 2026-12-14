"""A byte-level ELM327 stand-in that injects known adapter quirks, for tests and a future wizard rehearsal.

It replaces `serial.Serial`, so the real SerialLink, GuardedTransport and Collector run against it. Everything is
deterministic: time is a SimClock (reads advance it, nothing sleeps for real) and the only randomness is seeded.

Like an ELM327 it keeps a typed line in a buffer and runs it only when a carriage return arrives. The buffer survives
a close and reopen, because the adapter does not reset when the PC closes the port. Nothing here is verified against
real adapter behaviour: these are simulations of reported quirks.

    fake = FakeAdapter("searching_on_connect")
    fake.install(monkeypatch)        # patches serial.Serial and time.monotonic for serial_link
    Collector(lambda: GuardedTransport(SerialLink("COM9"), fake.clock), fake.clock, sink).run(120)
    fake.executed                    # every line the adapter ran, in order
"""
from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

import serial

from ..clock import SimClock
from .scenarios import SCENARIOS
from .vehicle import SimulatedLink

SERIAL_TIMEOUT = 0.05  # the port timeout SerialLink asks for; an empty read burns this much time
_HEX = set("0123456789ABCDEF")


@dataclass
class Reply:
    text: str
    delay: float = 0.0  # seconds before the first byte
    prompt: bool = True  # False: the '>' never arrives
    chunk: int = 0  # deliver this many bytes at a time ...
    gap: float = 0.0  # ... with this pause between chunks
    silent: bool = False  # nothing at all comes back


class FakeAdapter:
    def __init__(self, quirk: str | None = None, *, clock: SimClock | None = None, seed: int = 1,
                 scenario: str = "healthy_idle", port: str = "COM9") -> None:
        self.quirk, self.port, self.clock = quirk, port, clock or SimClock()
        self.rng = random.Random(f"fake:{quirk}:{seed}")
        self.sim = SimulatedLink(SCENARIOS[scenario], self.clock, seed)
        # state that outlives close/open, as on a real adapter
        self.line = ""
        self.out: list[tuple[float, int]] = []  # (time the byte reaches the PC, byte)
        # transcript
        self.typed: list[bytes] = []  # every write() from the PC, as received (before any loss)
        self.executed: list[str] = []  # lines run on CR that a real adapter would take as ELM327/OBD commands
        self.invalid: list[str] = []  # lines run on CR that were neither AT/ST nor pure hex: answered "?"
        self.opens = self.closes = self.n_obd = self.open_attempts = 0
        self.typed_at_open: list[int] = []  # len(typed) each time the port was opened
        self.is_open = False
        # knobs a quirk may set
        self.echo = "ok"  # ok | missing | garbled | late | late_ok
        self.lose_once = 0  # characters lost from the next hex request (adapter busy)
        self.hook: Callable[[FakeAdapter, str], Reply | str | None] | None = None
        self.open_error: Callable[[FakeAdapter], Exception | None] | None = None
        self.unplugged_at: float | None = None  # clock time the cable was pulled
        self.back_at: float | None = None  # clock time it is plugged in again (None: never)
        self.unplug_after_obd: int | None = None  # pull the cable after this many OBD requests have run
        self.unplug_mid_typing_after: int | None = None  # ... or while typing the next hex request
        self.unplug_error: Callable[[], Exception] = lambda: serial.SerialException(
            "ClearCommError failed (PermissionError(13, 'Access is denied.', None, 5))")
        self.version = "ELM327 v1.5"
        if quirk:
            QUIRKS[quirk](self)

    # -- what monkeypatch needs
    def install(self, monkeypatch) -> FakeAdapter:
        from ..links import serial_link
        monkeypatch.setattr(serial_link.serial, "Serial", self.open)
        monkeypatch.setattr(serial_link.time, "monotonic", self.clock.now)
        return self

    def open(self, port=None, rate=None, **_) -> FakeAdapter:
        now = self.clock.now()
        self.open_attempts += 1
        if self.gone:
            raise serial.SerialException(
                f"could not open port {port!r}: FileNotFoundError(2, 'The system cannot find the file specified.', "
                "None, 2)")
        if self.open_error and (exc := self.open_error(self)):
            raise exc
        self.opens += 1
        self.is_open = True
        self.typed_at_open.append(len(self.typed))
        if self.quirk in ("banner_on_open", "vlinker_banner_on_open", "garbage_on_open"):
            self._emit(self._open_noise(), now)
        return self

    @property
    def gone(self) -> bool:
        if self.unplugged_at is None:
            return False
        return self.back_at is None or self.clock.now() < self.back_at

    # -- pyserial surface used by SerialLink
    @property
    def in_waiting(self) -> int:
        self._check()
        return sum(1 for due, _ in self.out if due <= self.clock.now())

    def reset_input_buffer(self) -> None:
        self._check()
        now = self.clock.now()
        self.out = [(d, b) for d, b in self.out if d > now]  # bytes still on the wire arrive later

    def read(self, n: int = 1) -> bytes:
        self._check()
        if not any(d <= self.clock.now() for d, _ in self.out):
            nxt = min((d for d, _ in self.out), default=None)
            self.clock.sleep(SERIAL_TIMEOUT if nxt is None else min(SERIAL_TIMEOUT, max(nxt - self.clock.now(), 0)))
        due = sorted((x for x in self.out if x[0] <= self.clock.now()), key=lambda x: x[0])[:n]  # stable
        for x in due:
            self.out.remove(x)
        return bytes(b for _, b in due)

    def write(self, data: bytes) -> int:
        self._check()
        self.typed.append(bytes(data))
        now = self.clock.now()
        text = data.decode("ascii")
        hex_request = bool(text.strip("\r")) and set(text.strip("\r")) <= _HEX
        for i, ch in enumerate(text):
            if hex_request and i == 2 and self.unplug_mid_typing_after is not None \
                    and self.n_obd >= self.unplug_mid_typing_after:
                self.unplugged_at = now  # the cable comes out between two typed characters
                self._check()
            if hex_request and ch != "\r" and self.lose_once:
                self.lose_once -= 1  # this character never reaches the buffer
                continue
            self._echo(ch, now, i)
            if ch != "\r":
                self.line += ch
                continue
            line, self.line = self.line, ""
            self._execute(line)
        return len(data)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        self.closes += 1
        self.is_open = False

    # -- internals
    def _check(self) -> None:
        if self.gone:
            raise self.unplug_error()

    def _emit(self, data: bytes, start: float, chunk: int = 0, gap: float = 0.0) -> None:
        for i, b in enumerate(data):
            self.out.append((start + (i // chunk) * gap if chunk else start, b))

    @property
    def echo_delay(self) -> float:
        return {"late": 1.5, "late_ok": 0.4}.get(self.echo, 0.0)  # 1.5 s is longer than the 1 s echo wait

    def _echo(self, ch: str, now: float, i: int) -> None:
        if self.echo == "missing":
            return
        byte = b"#" if self.echo == "garbled" and i == 1 else ch.encode("ascii")  # second typed character is wrong
        self.out.append((now + self.echo_delay, byte[0]))

    def _open_noise(self) -> bytes:
        if self.quirk == "garbage_on_open":
            return bytes(self.rng.randrange(256) for _ in range(12))
        return b"\r\r" + (b"vLinker FS v1.2" if self.quirk == "vlinker_banner_on_open" else self.version.encode()) \
            + b"\r\r>"

    def normal(self, cmd: str) -> str:
        """The reply a healthy adapter on a healthy truck gives."""
        return self.sim.exchange(cmd, 5)

    def _execute(self, raw: str) -> None:
        cmd = raw.replace(" ", "").upper()
        if cmd.startswith(("AT", "ST")) or cmd and set(cmd) <= _HEX:
            self.executed.append(cmd)
        else:
            self.invalid.append(cmd)
        is_obd = bool(cmd) and set(cmd) <= _HEX
        self.n_obd += is_obd
        if is_obd and self.unplug_after_obd is not None and self.n_obd >= self.unplug_after_obd:
            self.unplugged_at = self.clock.now()
            return
        if not (cmd.startswith(("AT", "ST")) or is_obd):
            reply = Reply("?")
        else:
            reply = self.hook(self, cmd) if self.hook else None
            if reply is None:
                reply = Reply(self.version if cmd == "ATZ" else self.normal(cmd))
            elif isinstance(reply, str):
                reply = Reply(reply)
        if reply.silent:
            return
        now = self.clock.now() + self.echo_delay + reply.delay
        body = ("\r" + reply.text.replace("\n", "\r") + "\r\r" + (">" if reply.prompt else "")).encode("ascii", "replace")
        self._emit(body, now, reply.chunk, reply.gap)


# ---------------------------------------------------------------- the named scenarios
# Each one configures a FakeAdapter. The expected outcome of each is in tests/test_quirks.py.

def _in_window(fa: FakeAdapter, start: float, end: float = 1e9) -> bool:
    return start <= fa.clock.now() < end


def _obd(cmd: str) -> bool:
    return bool(cmd) and set(cmd) <= _HEX


def _hooked(quirk_fn):
    def configure(fa):
        fa.hook = quirk_fn(fa) if quirk_fn else None
    return configure


def _set(**kw):
    def configure(fa):
        for k, v in kw.items():
            setattr(fa, k, v)
    return configure


def _reply(cmd: str, text: str | Reply, *, after: float = 0.0, once: bool = False):
    """Answer `cmd` with `text` (after `after` seconds of clock time; `once` for a single time only)."""
    def configure(fa):
        used = []

        def hook(fa, c):
            if c == cmd and fa.clock.now() >= after and not (once and used):
                used.append(1)
                return text
            return None
        fa.hook = hook
    return configure


def _searching_prefix(fa: FakeAdapter):
    return lambda fa, c: Reply("SEARCHING...\n" + fa.normal(c)) if c == "0100" else None


def _slow(delay: float, only: str | None = None):
    def configure(fa):
        fa.hook = lambda fa, c: Reply(fa.normal(c), delay=delay) if _obd(c) and (only is None or c == only) \
            and fa.n_obd > 5 else None
    return configure


def _frag(chunk: int, gap: float):
    def configure(fa):
        fa.hook = lambda fa, c: Reply(fa.normal(c), chunk=chunk, gap=gap)
    return configure


def _silent_window(start: float, end: float = 1e9):
    def configure(fa):
        fa.hook = lambda fa, c: Reply("", silent=True) if _in_window(fa, start, end) else None
    return configure


def _unplug(after: int, back_after: float | None, exc: Callable[[], Exception] | None = None):
    def configure(fa):
        fa.unplug_after_obd = after
        if exc:
            fa.unplug_error = exc
        orig = fa._execute

        def execute(raw):
            was = fa.unplugged_at
            orig(raw)
            if back_after is not None and was is None and fa.unplugged_at is not None:
                fa.back_at = fa.unplugged_at + back_after
                fa.unplug_after_obd = None  # one pull only
        fa._execute = execute
    return configure


def _contention(exc: Callable[[], Exception]):
    return _set(open_error=lambda fa: exc())


def _garbled_vin(fa: FakeAdapter):
    """The VIN reply with its second message damaged: the damaged text still holds real VIN bytes."""
    def hook(fa, c):
        if c != "0902":
            return None
        lines = fa.normal(c).splitlines()
        lines[1] = lines[1][:-3] + "G0"
        return "\n".join(lines)
    return hook


def _startup_garbage_once(fa: FakeAdapter):
    """Line noise lands just after the first request is typed, ahead of its echo (once)."""
    state = {"done": False}
    orig = fa._echo

    def echo(ch, now, i):
        if not state["done"] and fa.n_obd >= 1 and ch == "0":
            state["done"] = True
            fa._emit(bytes(fa.rng.randrange(256) for _ in range(6)), now)
        orig(ch, now, i)
    fa._echo = echo


QUIRKS: dict[str, Callable[[FakeAdapter], None]] = {
    "clean": lambda fa: None,
    # echo
    "late_echo": _set(echo="late"),
    "late_echo_inside_limit": _set(echo="late_ok"),
    "missing_echo": _set(echo="missing"),
    "garbled_echo": _set(echo="garbled"),
    "chars_lost_from_request": _set(lose_once=2),
    # protocol search and banners
    "searching_on_connect": _hooked(_searching_prefix),
    "searching_then_unable": _reply("0100", "SEARCHING...\nUNABLE TO CONNECT"),
    "auto_protocol_reported": _reply("ATDPN", "A1"),
    "bus_init_error": _reply("0100", "BUS INIT: ERROR"),
    "banner_on_open": lambda fa: None,
    "vlinker_banner_on_open": lambda fa: None,
    "garbage_on_open": lambda fa: None,
    "garbage_before_echo_once": _startup_garbage_once,
    "banner_mid_session": _reply("010C", "ELM327 v1.5", after=20, once=True),
    "vlinker_banner_mid_session": _reply("010C", "vLinker FS v1.2", after=20, once=True),
    # adapter error texts
    "buffer_full": _reply("010C", "BUFFER FULL", after=20),
    "lv_reset": _reply("010C", "LV RESET", after=20, once=True),
    "no_data_pid": _reply("010F", "NO DATA"),
    "question_mark_pid": _reply("010F", "?"),
    "unable_to_connect": _reply("0100", "UNABLE TO CONNECT"),
    "bus_error": _reply("0100", "BUS ERROR"),
    "can_error": _reply("0100", "CAN ERROR"),
    "no_pwm_question": _reply("ATTP1", "?"),
    "no_pwm_no_data_for_everything": lambda fa: setattr(
        fa, "hook", lambda fa, c: "NO DATA" if _obd(c) else None),
    "no_memory_off": _reply("ATM0", "?"),
    "cosmetic_setting_unsupported": _reply("ATAT1", "?"),
    # non-STN adapters
    "st_question_mark": _reply("STI", "?"),
    "st_ok_garbage": _reply("STI", "OK"),
    # damaged data
    "invalid_hex": _reply("010C", "41 0C ZZ 11 22"),
    "odd_length_reply": _reply("010C", "41 6B 10 41 0C 1A F"),
    "short_reply": _reply("010C", "41 6B 10 41"),
    "overlong_reply": lambda fa: setattr(fa, "hook", lambda fa, c: Reply(
        SimulatedLink._frame(0x41, 0x0C, 0x1A, 0xF8, 0x00, 0x00, 0x00)) if c == "010C" else None),
    "endless_reply_no_prompt": _reply("010C", Reply("41 6B 10 " * 2000, prompt=False)),
    "garbled_vin_reply": _hooked(_garbled_vin),
    # timing
    "fragmented_mid_line": _frag(7, 0.02),
    "fragmented_mid_byte": _frag(1, 0.01),
    "slow_inside_timeout": _slow(1.5),
    "slow_beyond_timeout": _slow(3.0, "010C"),
    "missing_prompt": lambda fa: setattr(fa, "hook", lambda fa, c: Reply(
        fa.normal(c), prompt=False) if c == "010C" and fa.n_obd > 5 else None),
    # the link
    "usb_unplugged_mid_reply_returns": _unplug(60, 8),
    "usb_unplugged_oserror_returns": _unplug(60, 8, lambda: OSError(5, "Input/output error")),
    "usb_unplugged_forever": _unplug(60, None),
    "usb_unplugged_while_typing": lambda fa: setattr(fa, "unplug_mid_typing_after", 60),
    "port_contention_permissionerror": _contention(lambda: PermissionError(13, "Access is denied")),
    "port_contention_serialexception": _contention(lambda: serial.SerialException(
        "could not open port 'COM9': PermissionError(13, 'Access is denied.', None, 5)")),
    "port_missing": _contention(lambda: serial.SerialException(
        "could not open port 'COM9': FileNotFoundError(2, 'The system cannot find the file specified.', None, 2)")),
    "quiet_then_returns": _silent_window(40, 60),
    "quiet_forever": _silent_window(40),
}
