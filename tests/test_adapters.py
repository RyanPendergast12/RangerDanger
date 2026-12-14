"""Adapter profiles and identity: banners are untrusted text; nothing here has been checked on a real adapter."""
import threading

import pytest

from rangerdanger import config
from rangerdanger.adapters import identify_adapter
from rangerdanger.collector import Collector
from rangerdanger.detection.rules import load_rules
from rangerdanger.links.serial_link import SerialLink
from rangerdanger.pipeline import Session
from rangerdanger.protocol import obd
from rangerdanger.safety import GuardedTransport
from rangerdanger.simulator.fake_adapter import FakeAdapter, Reply
from rangerdanger.store import REAL_VEHICLE, Store

FTDI = {"vid": "0403", "pid": "6015"}


def test_vlinker_banner_with_ftdi_is_a_probable_match_never_proof():
    r = identify_adapter(ati="ELM327 v2.3\u202e\x1b[31m" + "A" * 500, at1="x\x00y" * 100,
                         usb={"vid": "0403\u202e", "pid": "\x07"})
    assert r["profile_id"] == "vgate_vlinker_fs_usb" and r["identity_confidence"] == "banner match"
    assert r["supports_stn"] is False and r["unverified"] is True
    assert any("not proof" in c for c in r["cautions"])
    assert "cannot prove" in r["genuine_clone_note"]


def test_vid_pid_alone_identifies_nothing():
    r = identify_adapter(ati="", usb=FTDI)
    assert r["profile_id"] == "unknown" and r["identity_confidence"] == "unknown"
    assert identify_adapter(ati="ELM327 v2.3", usb=None)["profile_id"] == "generic_elm327"  # no FTDI hint, no vLinker text


def test_named_vlinker_and_obdlink_and_old_banner():
    assert identify_adapter(ati="vLinker FS v1.2")["profile_id"] == "vgate_vlinker_fs_usb"
    assert identify_adapter(ati="ELM327 v1.4b", sti="STN2230 v5.10.3")["profile_id"] == "obdlink_ex"
    old = identify_adapter(ati="vLinker ELM327 v1.5", usb=FTDI)
    assert any("v1.x" in c for c in old["cautions"])


def test_firmware_is_never_guessed():
    vg = identify_adapter(ati="ELM327 v2.3", sti="?", usb=FTDI)["firmware"]
    assert vg["version"] is None and not vg["determinable"] and vg["meets_minimum"] is None
    assert "cannot be read" in vg["note"] and "2.2.78" in vg["note"] and "never flashes" in vg["note"]
    got = identify_adapter(ati="vLinker FS", at1="vLinker v2.2.70")["firmware"]
    assert got["version"] == "2.2.70" and got["meets_minimum"] is False and got["read_from"] == "AT@1"
    assert identify_adapter(ati="vLinker FS", sti="v2.3.04")["firmware"]["meets_minimum"] is True


def test_hostile_text_is_cleaned_and_capped():
    r = identify_adapter(ati="ELM327 v2.3\u202e\x1b[31m" + "A" * 500, at1="x\x00y" * 100,
                         usb={"vid": "0403\u202e", "pid": "\x07"})
    for k in ("banner", "at1"):
        assert r[k].isprintable() and len(r[k]) <= 60
    assert all(c.isprintable() for c in str(r["usb"]))


@pytest.mark.parametrize("text", ["BUFFER SMALL", "BUF SMALL", "BUFFERSMALL"])
def test_buffer_small_is_an_error_never_data(text):
    with pytest.raises(obd.ProtocolError) as e:
        obd.parse_frames(text)
    assert e.value.kind == "buffer_full"


@pytest.mark.parametrize("text", ["BUFFER SMALL", "BUF SMALL"])
def test_collector_logs_buffer_small_and_keeps_going(monkeypatch, text):
    fa = FakeAdapter("clean").install(monkeypatch)
    fa.hook = lambda fa, c: Reply(text) if c == "010C" and fa.clock.now() > 20 else None
    events, samples = [], []

    class S:
        def sample(self, t, s, v): samples.append(s)
        def frame(self, *a): pass
        def event(self, t, k, d): events.append((k, d))
        def connected(self, i): pass
        def tick(self, t): pass
    reason = Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, S(), threading.Event()).run(90)
    assert reason == "completed"
    assert any(k == "adapter_quirk" and d["quirk"] == "buffer_full" for k, d in events)
    assert "coolant_temp" in samples


def test_identity_is_recorded_in_capabilities(monkeypatch, tmp_path):
    store = Store(tmp_path / "t.db")
    s = Session(store, REAL_VEHICLE, load_rules(config.RULES_DIR), source="fake", synthetic=False)
    fa = FakeAdapter("clean").install(monkeypatch)
    reason = Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, s,
                       usb_hint=FTDI).run(60)
    s.finish(reason)
    ad = store.one("SELECT capabilities FROM sessions")["capabilities"]["adapter"]
    assert ad["profile_id"] == "simulator" and ad["simulated"] is True and ad["identity_confidence"] == "banner match"
    assert ad["banner"] == "ELM327 v1.4b" and ad["protocol_number"] == "1" and "PWM" in ad["protocol_name"]
    assert isinstance(ad["atrv_v"], float) and ad["usb"] == {"vid": "0403", "pid": "6015"}
    assert store.one("SELECT COUNT(*) n FROM events WHERE kind='adapter_identity'")["n"] == 1
    assert {"ATI", "AT@1", "ATDP"} <= {f["request"] for f in store.rows("SELECT request FROM frames")}


def test_a_protocol_other_than_pwm_stops_the_session(monkeypatch):
    fa = FakeAdapter("clean").install(monkeypatch)
    fa.hook = lambda fa, c: "2" if c == "ATDPN" else None
    ev = []

    class S:
        def sample(self, *a): pass
        def frame(self, *a): pass
        def event(self, t, k, d): ev.append((k, d))
        def connected(self, i): ev.append(("connected", i))
        def tick(self, t): pass
    reason = Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, S()).run(60)
    assert reason == "adapter_unsafe" and not [e for e in ev if e[0] == "connected"]
    assert any(k == "adapter_quirk" and d["quirk"] == "wrong_protocol" for k, d in ev)
