"""Adapter-quirk rehearsal: the real SerialLink, GuardedTransport and Collector against a byte-level fake ELM327.

Everything here is a simulation. It shows that the software fails safe against the quirks we know of; it does not show
how a real adapter behaves. See docs/ADAPTER-QUIRKS.md.
"""
import itertools
import json
import re
import threading
from pathlib import Path

import pytest

from rangerdanger import config
from rangerdanger.collector import MAX_RECONNECTS, Collector
from rangerdanger.detection.rules import load_rules
from rangerdanger.links.serial_link import SerialLink
from rangerdanger.pipeline import Session
from rangerdanger.protocol.signals import SIGNALS
from rangerdanger.queries import Queries
from rangerdanger.safety import GuardedTransport, LinkError, check
from rangerdanger.simulator.fake_adapter import QUIRKS, FakeAdapter
from rangerdanger.simulator.vehicle import SYNTHETIC_VIN
from rangerdanger.store import SIM_VEHICLE, Store

SRC = Path(__file__).resolve().parents[1] / "src" / "rangerdanger"
# Worst case for one connection attempt: 3 baud rates x 2 probes x (0.5 s echo + 2.5 s reply) = 18 s, then setup
# requests; 40 s is generous. Backoff between attempts is 1+2+4+8+16 s. Six attempts in all.
MAX_SESSION_S = (MAX_RECONNECTS + 1) * 40 + 31


class Sink:
    def __init__(self, stop=None, limit=2000):
        self.samples, self.events, self.frames, self.info = [], [], [], None
        self.stop, self.limit, self.now = stop, limit, 0.0

    def sample(self, t, signal, value): self.samples.append((t, signal, value))
    def event(self, t, kind, data): self.events.append((t, kind, data))
    def frame(self, *a): self.frames.append(a)
    def connected(self, info): self.info = info

    def tick(self, t):
        if t > self.limit:  # a runaway loop ends here and the test sees reason "stopped"
            self.stop.set()

    def kinds(self, kind):
        return [d for _, k, d in self.events if k == kind]

    @property
    def quirks(self):
        return {d["quirk"] for d in self.kinds("adapter_quirk")}


def run(monkeypatch, quirk, duration=120, sink_cls=Sink, **kw):
    fa = FakeAdapter(quirk, **kw).install(monkeypatch)
    stop = threading.Event()
    sink = sink_cls(stop)
    reason = Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, sink, stop).run(duration)
    return reason, sink, fa


# quirk -> (duration, end reason, adapter_quirk names logged, rpm ever sampled)
OPEN = None  # no time limit: only the retry budget may end the session
MATRIX = {
    "clean": (120, "completed", set(), True),
    "late_echo": (120, "never_connected", {"no_adapter"}, False),
    "late_echo_inside_limit": (120, "completed", set(), True),
    "missing_echo": (120, "never_connected", {"no_adapter"}, False),
    "garbled_echo": (120, "never_connected", {"no_adapter"}, False),
    "chars_lost_from_request": (120, "completed", {"echo_mismatch"}, True),
    "searching_on_connect": (120, "adapter_unsafe", {"searching"}, False),
    "searching_then_unable": (120, "adapter_unsafe", {"searching"}, False),
    "auto_protocol_reported": (120, "adapter_unsafe", {"auto_protocol"}, False),
    "bus_init_error": (120, "adapter_unsafe", {"bus_init"}, False),
    "banner_on_open": (120, "completed", set(), True),
    "vlinker_banner_on_open": (120, "completed", set(), True),
    "garbage_on_open": (120, "completed", set(), True),
    "garbage_before_echo_once": (120, "completed", {"echo_mismatch"}, True),
    "banner_mid_session": (120, "completed", {"adapter_reset"}, True),
    "vlinker_banner_mid_session": (120, "completed", {"adapter_reset"}, True),
    "buffer_full": (120, "completed", {"buffer_full"}, True),
    "lv_reset": (120, "completed", {"low_voltage_reset"}, True),
    "no_data_pid": (120, "completed", {"no_data"}, True),
    "question_mark_pid": (120, "completed", {"unknown_command"}, True),
    "unable_to_connect": (120, "never_connected", {"unable_to_connect"}, False),
    "bus_error": (120, "never_connected", {"bus_error"}, False),
    "can_error": (120, "never_connected", {"bus_error"}, False),
    "no_pwm_question": (120, "adapter_unsafe", {"no_pwm"}, False),
    "no_pwm_no_data_for_everything": (120, "never_connected", {"no_data"}, False),
    "no_memory_off": (120, "adapter_unsafe", {"unsupported_command"}, False),
    "cosmetic_setting_unsupported": (120, "completed", {"unsupported_command"}, True),
    "st_question_mark": (120, "completed", {"st_unsupported"}, True),
    "st_ok_garbage": (120, "completed", {"st_unsupported"}, True),
    "invalid_hex": (120, "completed", {"malformed"}, False),
    "odd_length_reply": (120, "completed", {"malformed"}, False),
    "short_reply": (120, "completed", {"malformed"}, False),
    "overlong_reply": (120, "completed", {"invalid_value"}, False),
    "endless_reply_no_prompt": (OPEN, "vehicle_stopped_answering", {"overflow"}, False),
    "garbled_vin_reply": (120, "completed", {"malformed"}, True),
    "fragmented_mid_line": (120, "completed", set(), True),
    "fragmented_mid_byte": (120, "completed", set(), True),
    "slow_inside_timeout": (120, "completed", set(), True),
    "slow_beyond_timeout": (OPEN, "vehicle_stopped_answering", {"timeout"}, False),
    "missing_prompt": (OPEN, "vehicle_stopped_answering", {"timeout"}, False),
    "usb_unplugged_mid_reply_returns": (120, "completed", {"link_lost", "port_missing"}, True),
    "usb_unplugged_oserror_returns": (120, "completed", {"link_lost", "port_missing"}, True),
    "usb_unplugged_forever": (OPEN, "vehicle_stopped_answering", {"link_lost", "port_missing"}, True),
    "usb_unplugged_while_typing": (OPEN, "vehicle_stopped_answering", {"link_lost", "port_missing"}, True),
    "port_contention_permissionerror": (OPEN, "port_busy", {"port_busy"}, False),
    "port_contention_serialexception": (OPEN, "port_busy", {"port_busy"}, False),
    "port_missing": (OPEN, "never_connected", {"port_missing"}, False),
    "quiet_then_returns": (120, "completed", {"no_adapter", "timeout"}, True),
    "quiet_forever": (OPEN, "vehicle_stopped_answering", {"no_adapter", "timeout"}, True),
}


def test_every_quirk_is_in_the_matrix():
    assert set(MATRIX) == set(QUIRKS)


@pytest.mark.parametrize("quirk", MATRIX)
def test_quirk_matrix(monkeypatch, quirk):
    duration, reason_want, quirks_want, rpm_want = MATRIX[quirk]
    reason, sink, fa = run(monkeypatch, quirk, duration)
    assert reason == reason_want
    assert sink.quirks == quirks_want
    assert any(s == "rpm" for _, s, _ in sink.samples) is rpm_want
    assert fa.opens == fa.closes  # every port that was opened was closed, once
    assert fa.clock.now() < max(MAX_SESSION_S, (duration or 0) + 20)  # bounded in simulated wall-clock time


# ---------------------------------------------------------------- what the adapter ever received

@pytest.mark.parametrize("quirk", MATRIX)
def test_adapter_only_ever_runs_allowlisted_commands(monkeypatch, quirk):
    _, _, fa = run(monkeypatch, quirk, MATRIX[quirk][0])
    for line in fa.executed:
        # On the allowlist, byte for byte. One exception: an aborted ATZ leaves "ATZ" typed in the adapter, and the next
        # probe joins it ("ATZATZ"). That is never a request: it has no digits to join to.
        assert re.fullmatch(r"(ATZ)+", line) or check(line) == line
    # A line the adapter could not parse ("04ATZ" after a lost character) is answered "?" and runs nothing, but it
    # must never be pure hex (that could be a service request) and never start with a command that writes anything.
    for line in fa.invalid:
        assert not set(line) <= set("0123456789ABCDEF")
    blob = " ".join(fa.executed)
    for banned in ("ATPP", "ATSP", "ATTP0", "ATMA", "ATSH", "ATWM", "ATE0", "ATBI"):
        assert banned not in blob
    assert not [x for x in fa.executed if x.startswith("ST") and x not in ("STI", "STDI")]
    assert not [x for x in fa.executed if re.fullmatch(r"(04|05|08|22|2F|10|11|14|27|2E|31|3E)[0-9A-F]*", x)]
    # a carriage return is never the first thing written after a port was opened, nor sent twice in a row
    typed = fa.typed
    assert all(not (a == b"\r" and b == b"\r") for a, b in itertools.pairwise(typed))
    assert all(typed[i] != b"\r" for i in fa.typed_at_open if i < len(typed))


@pytest.mark.parametrize("quirk", ["late_echo", "missing_echo", "garbled_echo"])
def test_unverified_echo_never_releases_a_request(monkeypatch, quirk):
    _, _, fa = run(monkeypatch, quirk)
    assert all(re.fullmatch(r"(ATZ)+", x) for x in fa.executed)  # only the deliberately unverified probe may run
    assert fa.n_obd == 0


def test_missing_echo_aborts_that_request_without_a_carriage_return(monkeypatch):
    fa = FakeAdapter().install(monkeypatch)
    link = SerialLink("COM9", 38400)
    fa.echo = "missing"  # the adapter stops echoing after the connection was made
    sent = len(fa.typed)
    with pytest.raises(LinkError, match="nothing was sent to the truck"):
        link.exchange("0100", 1)
    assert fa.typed[sent:] == [b"0100"]  # typed, never released
    assert fa.executed == ["ATZ"] and fa.line == "0100" and fa.closes == 1


def test_late_echo_beyond_the_wait_aborts_and_inside_it_runs(monkeypatch):
    fa = FakeAdapter().install(monkeypatch)
    link = SerialLink("COM9", 38400)
    fa.echo = "late"
    with pytest.raises(LinkError):
        link.exchange("0100", 1)
    assert fa.executed == ["ATZ"]
    fa2 = FakeAdapter("late_echo_inside_limit").install(monkeypatch)
    assert "41" in SerialLink("COM9", 38400).exchange("0100", 2)
    assert fa2.executed[-1] == "0100"


def test_a_character_lost_from_a_request_never_runs_another_service(monkeypatch):
    reason, sink, fa = run(monkeypatch, "chars_lost_from_request")
    assert reason == "completed"
    assert "04" not in fa.executed and "00" not in fa.executed
    assert fa.invalid == ["00ATZ"]  # the stub the adapter kept, joined to the next probe, answered "?"
    assert sink.kinds("reconnected") == [{"attempts": 1}]


# ---------------------------------------------------------------- SEARCHING, BUS INIT, automatic protocol

@pytest.mark.parametrize("quirk", ["searching_on_connect", "searching_then_unable", "bus_init_error"])
def test_a_search_or_init_while_forced_to_pwm_ends_the_session_at_once(monkeypatch, quirk):
    reason, sink, fa = run(monkeypatch, quirk, OPEN)
    assert reason == "adapter_unsafe"
    assert fa.executed[-1] == "0100"  # nothing was sent after the reply that showed the search
    assert fa.opens == fa.closes == 1  # no reconnect: it would search again
    assert sink.info is None and not [s for s in sink.samples if s[1] != "adapter_voltage"]
    assert "ATTP0" not in fa.executed and "ATSP0" not in fa.executed
    assert "never allowed" in sink.kinds("disconnect")[0]["detail"]


def test_automatic_protocol_mode_is_not_stripped_as_noise(monkeypatch):
    reason, sink, fa = run(monkeypatch, "auto_protocol_reported", OPEN)
    assert reason == "adapter_unsafe" and fa.executed[-1] == "ATDPN" and sink.info is None


# ---------------------------------------------------------------- "?" and non-STN adapters

@pytest.mark.parametrize("quirk", ["st_question_mark", "st_ok_garbage"])
def test_a_non_stn_adapter_is_unsupported_not_fatal_and_not_success(monkeypatch, quirk):
    reason, sink, _ = run(monkeypatch, quirk)
    assert reason == "completed"
    assert sink.info["adapter"]["stn"] is None  # "OK" or "?" is not an STN identity
    assert sink.kinds("adapter_quirk")[0] | {"explanation": ""} == {
        "quirk": "st_unsupported", "request": "STI", "explanation": ""}


def test_st_commands_are_never_used_beyond_sti():
    found = set()
    for path in SRC.rglob("*.py"):
        found |= set(re.findall(r'_ask\("(ST[A-Z0-9]+)"|send\("(ST[A-Z0-9]+)"', path.read_text(encoding="utf-8")))
    assert found == {("STI", "")}


def test_an_adapter_without_pwm_never_gets_an_obd_request(monkeypatch):
    for quirk in ("no_pwm_question", "no_memory_off"):
        reason, sink, fa = run(monkeypatch, quirk)
        assert reason == "adapter_unsafe" and fa.n_obd == 0 and fa.opens == 1
    assert "J1850 PWM" in sink.kinds("disconnect")[0]["detail"] or "ATM0" in sink.kinds("disconnect")[0]["detail"]


def test_an_adapter_that_answers_no_data_to_everything_gets_a_bounded_number_of_tries(monkeypatch):
    reason, sink, _ = run(monkeypatch, "no_pwm_no_data_for_everything", OPEN)
    assert reason == "never_connected"
    assert len(sink.kinds("disconnect")) == MAX_RECONNECTS + 1
    assert "J1850 PWM" in sink.kinds("disconnect")[0]["detail"]


# ---------------------------------------------------------------- the port and the cable

@pytest.mark.parametrize("quirk", ["port_contention_permissionerror", "port_contention_serialexception"])
def test_port_contention_is_explained_once_and_not_retried(monkeypatch, quirk):
    reason, sink, fa = run(monkeypatch, quirk, OPEN)
    assert reason == "port_busy"
    assert fa.open_attempts == 1  # no other baud rates, no reconnect loop
    detail = sink.kinds("disconnect")[0]["detail"]
    assert detail.startswith("COM9 is in use by another program") and "Close it" in detail
    assert not re.search(r"Errno|PermissionError|SerialException|\(13", detail)


def test_unplugging_mid_reply_is_plain_and_recovers_with_a_clean_handshake(monkeypatch):
    reason, sink, fa = run(monkeypatch, "usb_unplugged_mid_reply_returns")
    assert reason == "completed"
    details = [d["detail"] for d in sink.kinds("disconnect")]
    assert details[0].startswith("Lost contact with the adapter") and "Plug it back in" in details[0]
    assert details[1].startswith("COM9 was not found") and "Plug it in" in details[1]
    for d in details:
        assert not re.search(r"Errno|ClearCommError|Traceback|\(13", d)
    # After the second open: ATZ typed first, then the full setup, and 0100 before any polled request.
    after = fa.typed[fa.typed_at_open[1]:]
    assert after[0] == b"ATZ"
    first = next(i for i in range(len(fa.executed) - 1, 0, -1) if fa.executed[i] == "ATZ" and fa.executed[i - 1] != "ATZ")
    assert fa.executed[first:first + 8] == ["ATZ", "ATZ", "ATM0", "ATL0", "ATS1", "ATH1", "ATAT1", "ATI"]
    assert next(x for x in fa.executed[first:] if x[:2] not in ("AT", "ST")) == "0100"
    assert sink.kinds("reconnected")


def test_unplugging_while_typing_leaves_no_half_sent_request(monkeypatch):
    reason, _, fa = run(monkeypatch, "usb_unplugged_while_typing", OPEN)
    assert reason == "vehicle_stopped_answering"
    assert fa.line != "" and set(fa.line) <= set("0123456789ABCDEF")  # the stub is still in the adapter ...
    assert fa.typed[-1] != b"\r" and fa.executed[-1] != fa.line  # ... and no carriage return ever followed it
    assert fa.opens == fa.closes


def test_a_vanished_port_is_closed_exactly_once(monkeypatch):
    _, _, fa = run(monkeypatch, "usb_unplugged_oserror_returns")
    assert fa.closes == fa.opens == 2


# ---------------------------------------------------------------- bounded retries and timeouts

@pytest.mark.parametrize("quirk", [q for q, v in MATRIX.items() if v[0] is OPEN])
def test_open_ended_sessions_stop_inside_the_computed_worst_case(monkeypatch, quirk):
    reason, _, fa = run(monkeypatch, quirk, OPEN)
    assert reason != "stopped"  # "stopped" is the test's watchdog: the collector would have run on
    assert fa.clock.now() < MAX_SESSION_S


def test_an_adapter_that_connects_then_drops_every_time_is_not_retried_forever(monkeypatch):
    reason, sink, fa = run(monkeypatch, "slow_beyond_timeout", OPEN)
    assert reason == "vehicle_stopped_answering"
    assert len(sink.kinds("disconnect")) == MAX_RECONNECTS + 1 and fa.clock.now() < 120


def test_an_adapter_that_goes_quiet_and_returns_is_reconnected_and_one_that_does_not_is_given_up_on(monkeypatch):
    reason, sink, _ = run(monkeypatch, "quiet_then_returns")
    assert reason == "completed" and sink.kinds("reconnected")
    assert max(t for t, s, _ in sink.samples if s == "rpm") > 100  # data flows again after the gap
    reason, sink, _ = run(monkeypatch, "quiet_forever", OPEN)
    assert reason == "vehicle_stopped_answering" and len(sink.kinds("disconnect")) == MAX_RECONNECTS + 1


@pytest.mark.parametrize("quirk", ["slow_beyond_timeout", "missing_prompt", "endless_reply_no_prompt"])
def test_a_reply_that_never_finishes_closes_the_port_and_is_not_resent(monkeypatch, quirk):
    _, _, fa = run(monkeypatch, quirk, OPEN)
    for opened, nxt in zip(fa.typed_at_open, fa.typed_at_open[1:] + [len(fa.typed)], strict=True):
        assert fa.typed[opened] == b"ATZ"  # each new connection starts with the reset, not the old request


def test_slow_replies_inside_the_timeout_are_used(monkeypatch):
    reason, sink, _ = run(monkeypatch, "slow_inside_timeout", 200)
    assert reason == "completed" and not sink.kinds("disconnect")
    assert any(s == "rpm" for _, s, _ in sink.samples)


# ---------------------------------------------------------------- damaged and unsupported data

@pytest.mark.parametrize("quirk", ["invalid_hex", "odd_length_reply", "short_reply", "overlong_reply"])
def test_damaged_replies_never_become_samples(monkeypatch, quirk):
    reason, sink, _ = run(monkeypatch, quirk)
    assert reason == "completed" and not [s for s in sink.samples if s[1] == "rpm"]
    assert sink.kinds("comm_error") or sink.kinds("invalid_value")


@pytest.mark.parametrize("quirk", ["no_data_pid", "question_mark_pid"])
def test_unsupported_pid_is_asked_rarely_and_never_sampled(monkeypatch, quirk):
    reason, sink, fa = run(monkeypatch, quirk, 300)
    assert reason == "completed" and not [s for s in sink.samples if s[1] == "intake_temp"]
    assert fa.executed.count("010F") < 30  # the 30 s back-off protects the bus


def test_buffer_full_and_low_voltage_reset_are_recorded_and_the_adapter_is_set_up_again(monkeypatch):
    _, sink, fa = run(monkeypatch, "lv_reset")
    assert sink.kinds("adapter_reset") == [{"request": "010C"}]
    assert fa.executed.count("ATM0") == fa.executed.count("ATTP1") == 2  # once at connect, once after the reset
    _, sink, _ = run(monkeypatch, "buffer_full")
    assert max(t for t, s, _ in sink.samples if s == "rpm") < 21  # nothing invented after the overflow starts


@pytest.mark.parametrize("quirk", ["banner_mid_session", "vlinker_banner_mid_session"])
def test_a_restarted_adapter_is_configured_again(monkeypatch, quirk):
    _, sink, fa = run(monkeypatch, quirk)
    assert sink.kinds("adapter_reset") == [{"request": "010C"}]
    assert fa.executed.count("ATM0") == 2


# ---------------------------------------------------------------- privacy

def test_a_damaged_vin_reply_leaks_nothing(monkeypatch):
    _, sink, _ = run(monkeypatch, "garbled_vin_reply")
    text = json.dumps([sink.events, sink.frames, sink.info], default=str)
    for secret in (SYNTHETIC_VIN, SYNTHETIC_VIN[-6:], SYNTHETIC_VIN[:8], "46 54 5A 52", "46545A52", "FTZR"):
        assert secret not in text
    assert {d["request"] for d in sink.kinds("adapter_quirk")} == {"0902"}
    assert all(f[2] == "(VIN reply redacted)" for f in sink.frames if f[1] == "0902")


def test_quirk_events_hold_only_fixed_text(monkeypatch):
    for quirk in MATRIX:
        _, sink, _ = run(monkeypatch, quirk, MATRIX[quirk][0])
        for d in sink.kinds("adapter_quirk"):
            assert set(d) == {"quirk", "request", "explanation"}
            assert re.fullmatch(r"[a-z_]+", d["quirk"]) and (d["request"] is None or re.fullmatch(r"[0-9A-Z]{2,6}", d["request"]))


# ---------------------------------------------------------------- stored data and "unknown is not healthy"

def session_run(monkeypatch, tmp_path, quirk, duration=150):
    store = Store(tmp_path / f"{quirk}.db")
    published = []
    session = Session(store, SIM_VEHICLE, load_rules(config.RULES_DIR), source="fake-adapter", synthetic=True,
                      publish=published.append)
    fa = FakeAdapter(quirk).install(monkeypatch)
    reason = Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, session).run(duration)
    summary = session.finish(reason)
    return store, Queries(store).latest(SIM_VEHICLE), summary, published


def test_stale_no_data_and_unsupported_stay_apart(monkeypatch, tmp_path):
    store, latest, _, published = session_run(monkeypatch, tmp_path, "buffer_full")
    sig = latest["signals"]
    assert sig["rpm"]["validity"] == "stale" and sig["rpm"]["age_s"] > 100 and sig["rpm"]["value"] is not None
    assert sig["coolant_temp"]["validity"] == "valid"
    assert (sig["fuel_level"]["validity"], sig["fuel_level"]["support"], sig["fuel_level"]["value"]) == (
        "no_data", "unsupported", None)
    assert any(m["type"] == "event" and m["kind"] == "adapter_quirk" and m["data"]["quirk"] == "buffer_full"
               for m in published)
    assert [r["kind"] for r in store.rows("SELECT kind FROM events WHERE kind='adapter_quirk'")] == ["adapter_quirk"]


def test_a_signal_that_never_answered_is_not_healthy(monkeypatch, tmp_path):
    store, latest, summary, _ = session_run(monkeypatch, tmp_path, "no_data_pid")
    iat = latest["signals"]["intake_temp"]
    assert (iat["validity"], iat["value"], iat["age_s"], iat["support"]) == ("no_data", None, None, "supported")
    assert "intake_temp" not in summary["signals"]
    assert not store.rows("SELECT rule_id FROM detections")
    assert "healthy" not in json.dumps(summary).lower()
    assert all(v == "no_data" or v == "valid" or v == "stale" for v in (s["validity"] for s in latest["signals"].values()))


def test_a_rule_never_fires_on_signals_it_never_received(monkeypatch, tmp_path):
    _, _, summary, _ = session_run(monkeypatch, tmp_path, "invalid_hex")
    assert "rpm" not in summary["signals"]
    assert summary["rules"] == ["RD-DATA-001"]  # the only finding is "Signal stopped updating", never a verdict on rpm
    assert summary["end_reason"] == "completed" and summary["comm_errors"] > 0
    assert all(isinstance(v, str) and v for v in summary["rules_skipped"].values())


# ---------------------------------------------------------------- nothing else can reach the adapter

def test_ai_mcp_and_tools_cannot_reach_the_adapter():
    files = [*(SRC / "mcp_server").glob("*.py"), *(SRC / "ai").glob("*.py"), SRC / "tools.py"]
    assert len(files) >= 4
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+[.\w]*(safety|links|collector|serial)\b", text, re.MULTILINE), path.name
        for needle in ("GuardedTransport", "SerialLink", "Collector(", ".send(", "exchange(", "ProhibitedCommand"):
            assert needle not in text, (path.name, needle)


def test_no_quirk_widens_the_allowlist():
    from rangerdanger.safety import ADAPTER_COMMANDS
    assert ADAPTER_COMMANDS == frozenset({
        "ATZ", "ATWS", "ATD", "ATI", "AT@1", "ATM0", "ATL0", "ATS0", "ATS1", "ATH1", "ATAT1", "ATAL",
        "ATTP1", "ATDP", "ATDPN", "ATRV", "ATPC", "ATST32", "ATST64", "STI", "STDI"})
    assert len(SIGNALS) > 20


# ---------------------------------------------------------------- security review round: B1, N1

class StubThenLostProbe(FakeAdapter):
    """Drops '01' of the first 0104 (the stub '04' stays in the adapter's line buffer), then loses the whole next ATZ."""
    stage = 0

    def write(self, data):
        text = data.decode("ascii")
        if self.stage == 0 and text == "0104":
            self.stage = 1
            self.typed.append(bytes(data))
            for ch in "04":
                self._echo(ch, self.clock.now(), 0)
                self.line += ch
            return len(data)
        if self.stage == 1 and text == "ATZ":
            self.stage = 2
            self.typed.append(bytes(data))
            return len(data)  # every character lost: no echo, nothing in the buffer
        return super().write(data)


def test_a_stub_in_the_adapter_never_runs_when_the_probe_echo_is_empty(monkeypatch):
    fa = StubThenLostProbe().install(monkeypatch)
    sink = Sink(threading.Event())
    Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, sink, sink.stop).run(60)
    assert fa.stage == 2  # the scenario really happened
    assert "04" not in fa.executed  # Mode 04 (clear codes) never ran
    assert not [x for x in fa.executed if x.startswith("04")]


@pytest.mark.parametrize("quirk", ["missing_echo", "late_echo"])
def test_the_probe_never_sends_a_carriage_return_without_an_echo(monkeypatch, quirk):
    fa = FakeAdapter(quirk).install(monkeypatch)
    with pytest.raises(LinkError, match="No echo from the adapter. Unplug it for 10 seconds"):
        SerialLink("COM9", 38400)
    assert fa.executed == [] and b"\r" not in fa.typed and fa.opens == fa.closes == 1


def test_auto_protocol_mode_is_seen_before_the_first_request_is_put_on_the_bus(monkeypatch):
    reason, sink, fa = run(monkeypatch, "auto_protocol_reported", OPEN)
    assert reason == "adapter_unsafe" and "0100" not in fa.executed and fa.n_obd == 0
    assert fa.executed[-1] == "ATDPN" and sink.info is None


# ---------------------------------------------------------------- S7: serve --live needs a confirmation and a valid port

def test_serve_live_is_refused_without_the_parked_confirmation(monkeypatch, capsys):
    from rangerdanger import cli
    monkeypatch.setattr(cli, "Store", lambda *a, **k: pytest.fail("nothing may start before the checks"))
    monkeypatch.setattr(cli, "_port_in_use", lambda: pytest.fail("nothing may start before the checks"))
    assert cli.main(["serve", "--live", "COM5"]) == 2
    err = capsys.readouterr().err
    assert "--confirm-parked" in err and "Nothing was started" in err


@pytest.mark.parametrize("port", ["COM5; calc", "COM1234", "COM", "..\\COM5", "\\\\.\\COM5", "/dev/ttyUSB0", "5", " COM5",
                                  "COM5\n"])
def test_serve_live_refuses_a_bad_port_name_on_windows(monkeypatch, capsys, port):
    from rangerdanger import cli
    monkeypatch.setattr(cli.sys, "platform", "win32")
    monkeypatch.setattr(cli, "Store", lambda *a, **k: pytest.fail("nothing may start before the checks"))
    monkeypatch.setattr(cli, "_port_in_use", lambda: pytest.fail("nothing may start before the checks"))
    assert cli.main(["serve", "--live", port, "--confirm-parked"]) == 2
    assert "serial port name such as COM5" in capsys.readouterr().err


def test_port_name_rules_per_platform(monkeypatch):
    from rangerdanger import cli
    monkeypatch.setattr(cli.sys, "platform", "win32")
    assert [cli._valid_port(p) for p in ("COM5", "COM123", "com5", "/dev/ttyUSB0")] == [True, True, False, False]
    monkeypatch.setattr(cli.sys, "platform", "linux")
    assert [cli._valid_port(p) for p in ("/dev/ttyUSB0", "/dev/ttyACM1", "COM5", "/dev/sda", "/dev/tty/../sda")] == [
        True, True, False, False, False]


def test_start_live_script_passes_the_confirmation_only_after_its_own_prompt():
    text = (Path(__file__).parents[1] / "scripts" / "start-live.ps1").read_text(encoding="utf-8")
    assert text.index("Type PARKED to continue") < text.index("'--confirm-parked'")
    assert "Start-Server @('--live', $ComPort, '--confirm-parked')" in text
