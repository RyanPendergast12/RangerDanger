"""Collector failure paths, the serial link and session bookkeeping, without hardware."""
import itertools

import pytest

from rangerdanger import pipeline
from rangerdanger.clock import SimClock
from rangerdanger.collector import MAX_RECONNECTS, Collector
from rangerdanger.links import serial_link
from rangerdanger.pipeline import Runner, evaluate_recording
from rangerdanger.protocol import obd, signals
from rangerdanger.queries import Queries
from rangerdanger.safety import GuardedTransport, LinkError
from rangerdanger.simulator.scenarios import SCENARIOS
from rangerdanger.simulator.vehicle import SYNTHETIC_VIN, SimulatedLink
from rangerdanger.store import Store


class Sink:
    def __init__(self):
        self.samples, self.events, self.frames = [], [], []

    def sample(self, *a): self.samples.append(a)
    def event(self, *a): self.events.append(a)
    def frame(self, *a): self.frames.append(a)
    def connected(self, info): self.info = info
    def tick(self, t): pass


class Altered(SimulatedLink):
    """Simulator with some answers replaced. A reply may be text or a function of time."""

    def __init__(self, clock, scenario="healthy_idle", **replies):
        super().__init__(SCENARIOS[scenario], clock)
        self.replies, self.sent = {k.lstrip("_"): v for k, v in replies.items()}, []

    def exchange(self, command, timeout):
        self.sent.append((self.clock.now(), command))
        normal = super().exchange(command, timeout)
        reply = self.replies.get(command, self.replies.get("all"))
        if callable(reply):
            reply = reply(self.clock.now())
        return normal if reply is None else reply


def collect(duration=60, **kw):
    clock, sink = SimClock(), Sink()
    link = Altered(clock, **kw)
    reason = Collector(lambda: GuardedTransport(link, clock), clock, sink).run(duration)
    return reason, sink, link


def test_key_off_ends_the_session_after_bounded_retries():
    reason, sink, link = collect(3600, all=lambda t: "NO DATA" if t > 60 else None)
    assert reason == "vehicle_stopped_answering"
    assert sum(e[1] == "disconnect" for e in sink.events) == MAX_RECONNECTS + 1
    assert not any(e[1] == "reconnected" for e in sink.events)
    assert link.clock.now() < 300


def test_engine_off_stops_polling_to_save_the_battery():
    reason, _, link = collect(7200, _010C=lambda t: link_frame(0x41, 0x0C, 0, 0))
    assert reason == "engine_off_battery_saver"
    assert link.clock.now() < 700


def link_frame(*data):
    return SimulatedLink._frame(*data)


def test_adapter_without_truck_is_explained():
    reason, sink, _ = collect(60, _0100="UNABLE TO CONNECT", ATRV="0.3V")
    assert reason == "never_connected"
    assert "seated in the OBD port" in next(e[2]["detail"] for e in sink.events if e[1] == "disconnect")


def test_silent_mode3_is_empty_only_when_the_pcm_counts_zero():
    _, sink, _ = collect(60, _03="NO DATA")
    assert next(e[2] for e in sink.events if e[1] == "dtc") == {"stored": [], "pending": []}
    _, sink, _ = collect(60, _03="NO DATA", _0101=link_frame(0x41, 1, 0x82, 7, 0x65, 0))
    assert not any(e[1] == "dtc" for e in sink.events)


def test_codes_from_several_messages_keep_every_code():
    text = "\n".join([link_frame(0x43, 1, 0x71, 1, 0x74, 3, 0), link_frame(0x43, 4, 0x20, 0, 0, 0, 0)])
    _, sink, _ = collect(60, _03=text)
    assert next(e[2]["stored"] for e in sink.events if e[1] == "dtc") == ["P0171", "P0174", "P0300", "P0420"]


def test_requests_are_spaced_and_a_dead_signal_is_asked_rarely():
    _, _, link = collect(120, _0110="NO DATA")
    times = [t for t, _ in link.sent]
    assert min(b - a for a, b in itertools.pairwise(times)) >= .019
    assert sum(c == "0110" for _, c in link.sent) <= 10


def test_vin_is_masked_everywhere(tmp_path):
    store = Store(tmp_path / "t.db")
    Runner(store).simulate("healthy_idle")
    store.db.close()
    raw = b"".join(p.read_bytes() for p in tmp_path.iterdir())
    assert SYNTHETIC_VIN.encode() not in raw
    assert SYNTHETIC_VIN[-6:].encode().hex(" ").upper().encode() not in raw


def test_same_seed_same_recording(tmp_path):
    out = []
    for name in ("a", "b"):
        store = Store(tmp_path / f"{name}.db")
        Runner(store).simulate("malformed", seed=3)
        out.append(store.rows("SELECT t, signal, value FROM samples ORDER BY rowid"))
    assert out[0] == out[1]


def test_recording_reproduces_the_live_findings(tmp_path):
    store = Store(tmp_path / "t.db")
    runner = Runner(store)
    s = runner.simulate("overheating")
    live = {d["rule_id"] for d in Queries(store).detections(session=s.id)}
    again = {f["rule"] for f in evaluate_recording(store, s.n, runner.rules)["firings"]}
    assert live == again


def test_crashed_session_is_closed_honestly(tmp_path, monkeypatch):
    store = Store(tmp_path / "t.db")
    store.insert("sessions", vehicle_id="sim-ranger", started_at=pipeline.now_iso(), status="running", synthetic=1)
    Runner(store)
    assert Queries(store).sessions()[0]["end_reason"] == "interrupted"


def test_decoding_table():
    for pid, data, want in ((0x0C, b"\x1a\xf8", 1726), (0x05, b"\x7b", 83), (0x06, b"\x80", 0), (0x10, b"\x01\xc2", 4.5),
                            (0x14, b"\x5a\x80", .45), (0x0E, b"\x80", 0)):
        assert signals.decode(pid, data) == want
    with pytest.raises(ValueError):
        signals.decode(0x0C, b"\x1a")
    with pytest.raises(ValueError):
        signals.decode(0x0C, b"\xff\xff")  # 16383 rpm
    assert obd.decode_dtc(*obd.encode_dtc("U1900")) == "U1900"


class FakeSerial:
    """Answers one baud rate like an ELM327, including echo."""
    good_rate = 38400

    def __init__(self, port, rate, **_):
        self.rate, self.buf, self.in_waiting = rate, b"", 0

    def reset_input_buffer(self): self.buf = b""

    def write(self, data):
        if self.rate != self.good_rate:
            self.buf = b"\xf8\x00"
        else:
            self.buf += data + (b"\rELM327 v1.4b\r\r>" if data == b"\r" else b"")

    def read(self, n):
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def close(self): pass


def test_serial_link_finds_the_baud_rate_and_drops_the_echo(monkeypatch):
    monkeypatch.setattr(serial_link.serial, "Serial", FakeSerial)
    link = serial_link.SerialLink("COM99")
    assert link.baud == 38400
    assert link.exchange("ATI", .2) == "ELM327 v1.4b"
    link.close()
    with pytest.raises(LinkError):
        link.exchange("ATI", .2)


def test_discover_ranks_likely_adapters(monkeypatch):
    class P:
        def __init__(self, device, description, hwid=""):
            self.device, self.description, self.hwid = device, description, hwid
            self.manufacturer = self.product = self.vid = self.pid = None
    monkeypatch.setattr(serial_link.list_ports, "comports", lambda: [
        P("COM1", "Communications Port"), P("COM7", "OBDLink EX"), P("COM8", "Standard Serial", "BTHENUM\\X")])
    found = serial_link.discover()
    assert found[0]["port"] == "COM7"
    assert next(p for p in found if p["port"] == "COM8")["kind"] == "bluetooth"
