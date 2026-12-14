"""Connection wizard backend, driven through the real collector and the byte-level fake adapter."""
import pytest
from fastapi.testclient import TestClient

from rangerdanger import config, wizard
from rangerdanger.api.app import create_app
from rangerdanger.collector import Collector
from rangerdanger.detection.rules import load_rules
from rangerdanger.links.serial_link import SerialLink
from rangerdanger.pipeline import Session
from rangerdanger.queries import Queries
from rangerdanger.safety import GuardedTransport
from rangerdanger.simulator.fake_adapter import FakeAdapter
from rangerdanger.store import REAL_VEHICLE, Store

PORT = [{"port": "COM9", "description": "USB Serial Port (COM9)", "manufacturer": "FTDI", "vid": "0403",
         "pid": "6015", "likely_adapter": True, "kind": "usb"}]
STEPS = ["driver", "port", "adapter", "profile", "parked", "connect", "protocol", "pids", "codes", "freeze_readiness",
         "modules", "baseline", "coverage", "report", "disconnect"]


def record(monkeypatch, tmp_path, quirk, duration=120):
    store = Store(tmp_path / f"{quirk}.db")
    s = Session(store, REAL_VEHICLE, load_rules(config.RULES_DIR), source="fake", synthetic=False)
    fa = FakeAdapter(quirk).install(monkeypatch)
    reason = Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, s,
                       usb_hint={"vid": "0403", "pid": "6015"}).run(duration)
    s.finish(reason)
    return Queries(store), reason


def by_id(w):
    assert [x["id"] for x in w["steps"]] == STEPS
    for st in w["steps"]:
        assert set(st) >= {"id", "title", "status", "plain_english_detail", "next_action", "evidence", "simulated"}
        assert st["status"] in {"done", "current", "pending", "blocked", "needs_hardware", "unavailable"}
    return {x["id"]: x for x in w["steps"]}


def test_no_hardware_no_session_asks_for_the_adapter(tmp_path):
    w = wizard.build(Queries(Store(tmp_path / "t.db")), [], False)
    st = by_id(w)
    assert st["driver"]["status"] == "needs_hardware" and w["current_step"] == "driver"
    assert "cannot check the driver" in st["driver"]["plain_english_detail"] and "Device Manager" in st["driver"]["plain_english_detail"]
    assert w["vehicle_state"]["state"] == "disconnected" and "parked" in w["parked_banner"].lower()
    assert not w["simulated"] and w["read_only"]


def test_several_ports_warn_and_forscan_is_mentioned(tmp_path):
    st = by_id(wizard.build(Queries(Store(tmp_path / "t.db")), PORT * 2, False))
    assert st["port"]["status"] == "current" and "Several" in st["port"]["plain_english_detail"]
    assert "FORScan" in st["port"]["plain_english_detail"]


def test_a_whole_clean_flow_is_simulated_and_says_so(monkeypatch, tmp_path):
    q, reason = record(monkeypatch, tmp_path, "clean")
    assert reason == "completed"
    w = wizard.build(q, PORT, False)
    st = by_id(w)
    assert w["simulated"] and all(x["simulated"] for x in w["steps"])  # a fake adapter proves the software path only
    assert all("proves the software path, not your truck" in x["plain_english_detail"] for x in w["steps"])
    for sid in ("adapter", "connect", "protocol", "pids", "codes", "modules", "coverage", "disconnect"):
        assert st[sid]["status"] == "done", sid
    assert st["protocol"]["evidence"]["protocol_number"] == "1"
    assert st["adapter"]["evidence"]["profile_id"] == "simulator"
    assert "not reachable in this release" in st["modules"]["plain_english_detail"]
    counts = st["coverage"]["evidence"]["counts"]
    assert counts["unsupported"] > 0 and counts["valid"] > 0  # kept apart
    assert st["baseline"]["status"] != "done" and "1 of 3" in st["baseline"]["plain_english_detail"]
    assert w["adapter"]["profile_id"] == "simulator"


@pytest.mark.parametrize("quirk,step,word", [
    ("port_contention_permissionerror", "port", "FORScan"),
    ("searching_on_connect", "protocol", "never allowed"),
    ("auto_protocol_reported", "protocol", "automatic protocol"),
    ("no_pwm_question", "protocol", "J1850 PWM"),
    ("unable_to_connect", "connect", "key is ON"),
    ("echo_mismatch_forever", "adapter", None),
])
def test_blocked_steps_and_plain_next_actions(monkeypatch, tmp_path, quirk, step, word):
    if quirk == "echo_mismatch_forever":
        quirk = "missing_echo"
    q, reason = record(monkeypatch, tmp_path, quirk, None)
    w = wizard.build(q, PORT, False)
    st = by_id(w)
    assert st[step]["status"] == "blocked", (reason, [(k, v["status"]) for k, v in st.items()])
    assert st[step]["next_action"]
    if word:
        assert word in st[step]["plain_english_detail"] + st[step]["next_action"]
    later = STEPS[STEPS.index(step) + 1:]
    assert not [s for s in later if st[s]["status"] == "done" and s not in ("profile", "disconnect", "coverage")]
    assert st["disconnect"]["status"] != "current"


def test_no_pwm_still_shows_which_adapter_was_found(monkeypatch, tmp_path):
    q, _ = record(monkeypatch, tmp_path, "no_pwm_question", None)
    st = by_id(wizard.build(q, PORT, False))
    assert st["adapter"]["status"] == "done" and st["adapter"]["evidence"]["profile_id"] == "simulator"


def test_lost_connection_blocks_the_baseline(monkeypatch, tmp_path):
    q, reason = record(monkeypatch, tmp_path, "usb_unplugged_forever", None)
    assert reason == "vehicle_stopped_answering"
    assert by_id(wizard.build(q, PORT, False))["baseline"]["status"] == "blocked"


def test_stale_signals_are_not_called_valid_after_a_lost_connection(monkeypatch, tmp_path):
    q, _ = record(monkeypatch, tmp_path, "usb_unplugged_forever", None)
    ev = by_id(wizard.build(q, PORT, False))["coverage"]["evidence"]["counts"]
    assert ev["stale"] > 0 and ev["valid"] == 0


@pytest.mark.parametrize("rpm,running,state", [
    (None, False, "disconnected"), (None, True, "unknown"), ({"validity": "stale", "value": 800}, True, "unknown"),
    ({"validity": "valid", "value": 0}, True, "key_on_engine_off"),
    ({"validity": "valid", "value": 750}, True, "engine_running"),
    ({"validity": "valid", "value": 250}, True, "unknown"), ({"validity": "valid", "value": 400}, True, "unknown")])
def test_vehicle_state_machine_uses_rpm_only(rpm, running, state):
    assert wizard.vehicle_state(running, rpm)["state"] == state


def test_wizard_endpoint_and_status_carry_the_adapter(monkeypatch, tmp_path):
    with TestClient(create_app(Store(tmp_path / "t.db")), base_url="http://127.0.0.1:8420") as c:
        r = c.get("/api/wizard")
        assert r.status_code == 200 and [s["id"] for s in r.json()["steps"]] == STEPS
        assert c.get("/api/wizard", params={"vehicle_id": "nope"}).status_code == 404
        assert c.get("/api/status").json()["adapter"] is None
        c.post("/api/simulator/start", json={"scenario": "healthy_idle", "speed": 0})
        c.app.state.runner._thread.join(60)
        w = c.get("/api/wizard", params={"vehicle_id": "sim-ranger"}).json()
        assert w["simulated"] and w["steps"][0]["simulated"]


def test_parked_is_pending_until_a_live_session_was_started_with_the_confirmation(monkeypatch, tmp_path):
    st = by_id(wizard.build(Queries(Store(tmp_path / "e.db")), PORT, False))
    assert st["parked"]["status"] == "pending"  # real vehicle, nothing started
    q, _ = record(monkeypatch, tmp_path, "clean")  # a session that never went through the confirmed start route
    st = by_id(wizard.build(q, PORT, False, REAL_VEHICLE))
    assert st["parked"]["status"] != "done"


def test_the_start_route_records_the_confirmation_and_the_wizard_reads_it(monkeypatch, tmp_path):
    with TestClient(create_app(Store(tmp_path / "t.db")), base_url="http://127.0.0.1:8420") as c:
        runner = c.app.state.runner

        def fake_live(port, baud=None):  # the real collector and a byte-level fake adapter, run to the end
            s = Session(runner.store, REAL_VEHICLE, load_rules(config.RULES_DIR), source="fake", synthetic=False)
            fa = FakeAdapter("clean").install(monkeypatch)
            fa.hook = lambda fa, c: "?" if c in ("AT@1", "STI") else None  # does not call itself a simulator
            s.finish(Collector(lambda: GuardedTransport(SerialLink(port), fa.clock), fa.clock, s).run(60))
            return s
        monkeypatch.setattr(runner, "live", fake_live)
        assert c.post("/api/hardware/start", json={"port": "COM9"}).status_code == 422  # no confirmation, no start
        assert c.post("/api/hardware/start", json={"port": "COM9", "confirm_parked": True}).status_code == 200
        w = c.get("/api/wizard", params={"vehicle_id": REAL_VEHICLE}).json()
        st = {x["id"]: x for x in w["steps"]}
        assert not w["simulated"] and st["adapter"]["evidence"]["profile_id"] == "generic_elm327"
        assert st["parked"]["status"] == "done" and "started with that confirmation" in st["parked"]["plain_english_detail"]
        ev = c.app.state.runner.store.rows("SELECT kind FROM events WHERE kind='parked_confirmed'")
        assert len(ev) == 1


def test_the_demo_never_shows_the_parked_step_as_done(tmp_path):
    with TestClient(create_app(Store(tmp_path / "t.db")), base_url="http://127.0.0.1:8420") as c:
        c.post("/api/simulator/start", json={"scenario": "healthy_idle", "speed": 0})
        c.app.state.runner._thread.join(60)
        st = {x["id"]: x for x in c.get("/api/wizard", params={"vehicle_id": "sim-ranger"}).json()["steps"]}
        assert st["parked"]["status"] in ("pending", "current")
        assert "the demo does not ask for the parked confirmation; a real session will" in st["parked"]["plain_english_detail"]


def test_a_simulation_does_not_read_as_done_for_steps_nothing_ran(monkeypatch, tmp_path):
    q, _ = record(monkeypatch, tmp_path, "clean")
    st = by_id(wizard.build(q, PORT, False))
    for sid in ("driver", "port"):
        assert st[sid]["status"] == "unavailable" and "no adapter is involved" in st[sid]["plain_english_detail"].lower()
    assert st["profile"]["status"] == "unavailable"
    assert st["parked"]["status"] != "done"
