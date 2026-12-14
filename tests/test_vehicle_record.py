"""The vehicle record and the owner's local file: untrusted input, evidence labels, no leaks."""
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rangerdanger import config, vehicle_record
from rangerdanger.ai.assistant import Assistant
from rangerdanger.api.app import create_app
from rangerdanger.collector import Collector
from rangerdanger.detection.rules import load_rules
from rangerdanger.links.serial_link import SerialLink
from rangerdanger.pipeline import Session
from rangerdanger.queries import Queries
from rangerdanger.safety import GuardedTransport
from rangerdanger.simulator.fake_adapter import FakeAdapter
from rangerdanger.store import REAL_VEHICLE, SIM_VEHICLE, Store

EXAMPLE = Path(__file__).parents[1] / "vehicle-profiles" / "ford" / "ranger-2004.local.example.yaml"
MARK = "QQMARKERQQ"
VIN = "1FTZR45E54PA12345"  # 17 characters, made up for the test
URL = "http://127.0.0.1:8420"


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    (tmp_path / "vehicle-local").mkdir()
    return tmp_path / "vehicle-local" / "ranger.yaml"


GOOD = f"""schema: 1
profile: ford/ranger-2004
owner_reported:
  engine: {{value: "3.0L", basis: label, evidence: MEASURED}}
battery: {{model: {MARK}, rated_cca: 650, installed_date: "2021-05-01", health: unknown}}
odometer: {{km: 120000, as_of: "2026-12-01"}}
incident_log:
  - {{date: "2026-01-02", summary: "no-crank once {MARK}", attributed_to: terminals, source: mechanic}}
unknown_key: ignored
"""


def test_missing_file_is_normal(data):
    o = vehicle_record.load_overlay()
    assert o["status"] == "absent" and not o["data"]


def test_good_file_loads_and_every_field_is_owner_reported(data):
    data.write_text(GOOD, encoding="utf-8")
    o = vehicle_record.load_overlay()
    assert o["status"] == "loaded" and "unknown_key" not in o["data"]
    rec = vehicle_record.build_record({"id": REAL_VEHICLE, "synthetic": False, "profile": "ford/ranger-2004",
                                       "engine": "unconfirmed", "profile_data": {}}, {"discovered": False}, o)
    owner = [f for f in rec["fields"] if f["key"].startswith("owner:")]
    assert owner and {f["evidence"] for f in owner} == {"OWNER-REPORTED"}  # the file's own "MEASURED" is ignored
    assert rec["verified_on_vehicle"] is False
    assert all({"evidence", "source"} <= set(f) for f in rec["fields"])


@pytest.mark.parametrize("text", [f"notes: ['{VIN}']", f"x: {VIN.lower()}", f"# {VIN}\nschema: 1", "a: \"\\x31FTZR45E54PA12345\""])
def test_vin_like_strings_are_refused_without_echo(data, text):
    data.write_text(text, encoding="utf-8")
    o = vehicle_record.load_overlay()
    assert o["status"] == "refused" and not o["data"]
    assert "VIN-like" in o["message"] and VIN[:8] not in o["message"]


def test_malformed_oversize_and_wrong_shape_are_refused(data):
    data.write_text("a: [unclosed " + MARK, encoding="utf-8")
    o = vehicle_record.load_overlay()
    assert o["status"] == "refused" and MARK not in o["message"]
    data.write_text("- just\n- a list", encoding="utf-8")
    assert vehicle_record.load_overlay()["status"] == "refused"
    data.write_text("notes: [" + "'x', " * 20000 + "]", encoding="utf-8")
    assert data.stat().st_size > vehicle_record.MAX_BYTES
    assert "larger" in vehicle_record.load_overlay()["message"]
    data.write_bytes(b"\xff\xfe\x00bad")
    assert vehicle_record.load_overlay()["status"] == "refused"
    data.write_text("profile: other/truck\n", encoding="utf-8")
    assert vehicle_record.load_overlay()["status"] == "refused"


def test_hostile_text_is_stripped_and_capped(data):
    data.write_text("notes: ['a\\u202eb\\x1b[m" + "z" * 900 + "']\nbattery: {model: \"m\\u200f\\x07x\", rated_cca: 99999}\n",
                    encoding="utf-8")
    d = vehicle_record.load_overlay()["data"]
    assert all(c.isprintable() for n in d["notes"] for c in n) and len(d["notes"][0]) <= 300
    assert d["battery"]["model"] == "mx" and d["battery"]["rated_cca"] is None


def test_the_example_file_loads_and_is_labelled_an_example(data):
    shutil.copy(EXAMPLE, data)
    o = vehicle_record.load_overlay(profile="ford/ranger-2004")
    assert o["status"] == "loaded" and o["example"] is True
    rec = vehicle_record.build_record({"id": REAL_VEHICLE, "synthetic": False, "profile": "ford/ranger-2004",
                                       "engine": "unconfirmed", "profile_data": {}}, {"discovered": False}, o)
    assert "EXAMPLE" in rec["label"] and all(f["example"] for f in rec["fields"] if f["key"].startswith("owner:"))
    assert vehicle_record.owner_battery(o)["label"].count("EXAMPLE") == 1


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(Store(tmp_path / "t.db")), base_url=URL) as c:
        yield c


def test_record_endpoint_labels_and_404(api, data):
    data.write_text(GOOD, encoding="utf-8")
    assert api.get("/api/vehicles/nope/record").status_code == 404
    r = api.get(f"/api/vehicles/{REAL_VEHICLE}/record").json()
    assert r["overlay"]["status"] == "loaded" and not r["synthetic"] and r["verified_on_vehicle"] is False
    assert {f["evidence"] for f in r["fields"]} <= set(r["evidence_classes"])
    assert any(f["key"] == "owner:battery_model" and f["value"] == MARK for f in r["fields"])
    sim = api.get(f"/api/vehicles/{SIM_VEHICLE}/record").json()
    assert sim["synthetic"] and "SYNTHETIC" in sim["label"] and sim["overlay"]["status"] == "not_applicable"
    assert MARK not in str(sim) and not any(f["key"].startswith("owner:") for f in sim["fields"])


def test_simulation_never_produces_measured(api, data, monkeypatch):
    store = api.app.state.runner.store
    s = Session(store, REAL_VEHICLE, load_rules(config.RULES_DIR), source="fake", synthetic=False)
    fa = FakeAdapter("clean").install(monkeypatch)  # a simulator behind a serial link: still not a truck
    s.finish(Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, s).run(40))
    rec = api.get(f"/api/vehicles/{REAL_VEHICLE}/record").json()
    assert rec["verified_on_vehicle"] is False and not [f for f in rec["fields"] if f["evidence"] == "MEASURED"]
    api.post("/api/simulator/start", json={"scenario": "healthy_idle", "speed": 0})
    api.app.state.runner._thread.join(60)
    assert not [f for f in api.get(f"/api/vehicles/{SIM_VEHICLE}/record").json()["fields"] if f["evidence"] == "MEASURED"]


def test_measured_appears_only_for_a_non_simulator_adapter(data):
    caps = {"discovered": True, "session": "S-000001", "pids": ["0C"], "adapter": {
        "profile_id": "vgate_vlinker_fs_usb", "protocol_number": "1", "protocol_name": "SAE J1850 PWM", "banner": "x",
        "identity_confidence": "banner match"}}
    v = {"id": REAL_VEHICLE, "synthetic": False, "profile": "p", "engine": "unconfirmed", "profile_data": {}}
    rec = vehicle_record.build_record(v, caps, vehicle_record.load_overlay())
    assert rec["verified_on_vehicle"] is True and {"measured:protocol", "measured:pids"} <= {f["key"] for f in rec["fields"]}
    caps["adapter"]["simulated"] = True
    assert vehicle_record.build_record(v, caps, vehicle_record.load_overlay())["verified_on_vehicle"] is False


def test_overlay_never_leaks_into_exports_reports_audit_or_logs(api, data, monkeypatch, caplog):
    data.write_text(GOOD, encoding="utf-8")
    store = api.app.state.runner.store
    s = Session(store, REAL_VEHICLE, load_rules(config.RULES_DIR), source="fake", synthetic=False)
    fa = FakeAdapter("clean").install(monkeypatch)
    s.finish(Collector(lambda: GuardedTransport(SerialLink("COM9"), fa.clock), fa.clock, s).run(40))
    texts = [api.get(f"/api/sessions/{s.id}/export.json").text, api.get(f"/api/sessions/{s.id}/export.csv").text,
             api.get("/api/audit").text, api.get(f"/api/vehicles/{REAL_VEHICLE}/capabilities").text,
             api.get(f"/api/vehicles/{REAL_VEHICLE}/overview").text, api.get(f"/api/sessions/{s.id}").text,
             api.get("/api/wizard").text, api.get("/api/status").text]
    for fmt in ("json", "md", "html"):
        texts.append(api.get("/api/report", params={"vehicle_id": REAL_VEHICLE, "session": s.id, "fmt": fmt}).text)
        texts.append(api.get("/api/report", params={"vehicle_id": REAL_VEHICLE, "fmt": fmt}).text)
    assert all(MARK not in t for t in texts) and MARK not in caplog.text


def test_owner_battery_reaches_the_investigation_context_and_the_local_assistant(data, tmp_path):
    data.write_text(GOOD, encoding="utf-8")
    store = Store(tmp_path / "c.db")
    ctx = Queries(store).owner_context(REAL_VEHICLE)
    assert ctx["evidence"] == "OWNER-REPORTED" and ctx["battery"]["model"] == MARK
    assert Queries(store).owner_context(SIM_VEHICLE) is None
    text, _ = Assistant(store).context(REAL_VEHICLE, None, "battery", 16000)
    assert MARK in text and "OWNER-REPORTED" in text
    store.save_settings({"ai_base_url": "http://example.com/v1", "ai_allow_remote": True})
    assert MARK not in Assistant(store).context(REAL_VEHICLE, None, "battery", 16000)[0]  # never to a remote model
    sim, _ = Assistant(store).context(SIM_VEHICLE, None, "battery", 16000)
    assert MARK not in sim


# ---------------------------------------------------------------- review round: VIN bypasses and hostile YAML
import threading
import time

FAKE = "1FTYR44U54PA12345"  # a made-up 17-character pattern
FULLWIDTH = FAKE.translate(str.maketrans("0123456789ABCDEFGHJKLMNPRSTUVWXYZ", "０１２３４５６７８９ＡＢＣＤＥＦＧＨＪＫＬＭＮＰＲＳＴＵＶＷＸＹＺ"))
BYPASS = {
    "plain": f"notes:\n  - '{FAKE}'\n",
    "zwsp": f"notes:\n  - 'vin {FAKE[:8]}\u200b{FAKE[8:]}'\n",
    "soft_hyphen": f"notes:\n  - 'v {FAKE[:8]}\u00ad{FAKE[8:]}'\n",
    "bidi": f"notes:\n  - '{FAKE[:5]}\u202e{FAKE[5:]}'\n",
    "longer_token": f"notes:\n  - 'v X{FAKE}'\n",
    "longer_token_after": f"notes:\n  - '{FAKE}99'\n",
    "fullwidth": f"notes:\n  - 'v {FULLWIDTH}'\n",
    "spaces": "notes:\n  - 'v " + " ".join(FAKE) + "'\n",
    "hyphens": "notes:\n  - '" + "-".join(FAKE) + "'\n",
    "dots": "notes:\n  - '" + ".".join(FAKE) + "'\n",
    "groups": f"notes:\n  - '{FAKE[:5]} {FAKE[5:9]} {FAKE[9:]}'\n",
    "split_list": f"notes:\n  - '{FAKE[:9]}'\n  - '{FAKE[9:]}'\n",
    "split_three": f"notes:\n  - '{FAKE[:6]}'\n  - '{FAKE[6:12]}'\n  - '{FAKE[12:]}'\n",
    "split_values": f"battery:\n  model: '{FAKE[:9]}'\n  health: '{FAKE[9:]}'\n",
    "comment_spaced": "# " + " ".join(FAKE) + "\nschema: 1\n",
    "in_comment_zwsp": f"# {FAKE[:8]}\u200b{FAKE[8:]}\nschema: 1\n",
    "escaped": 'notes:\n  - "\\u0031FTYR44U54PA12345"\n',
}


@pytest.mark.parametrize("name", BYPASS)
def test_every_vin_bypass_is_refused_without_echo(data, name):
    data.write_text(BYPASS[name], encoding="utf-8")
    o = vehicle_record.load_overlay()
    assert o["status"] == "refused" and not o["data"], name
    assert "VIN" in o["message"] and FAKE[:6] not in o["message"]


def test_ordinary_notes_are_not_mistaken_for_a_vin(data):
    data.write_text("notes:\n  - 'Replaced battery 2021, no crank twice'\n  - 'Oil change 2026-12-14 at 123456 km'\n"
                    "  - 'ford ranger 2004 4x4 edge 3.0 liter v6'\n  - 12345678901234567\nbattery: {model: 'Group 65 650 CCA'}\n",
                    encoding="utf-8")
    assert vehicle_record.load_overlay()["status"] == "loaded"


def _fast(path):
    out = {}

    def go():
        t = time.time()
        try:
            out["r"] = vehicle_record.load_overlay(path)
        except BaseException as exc:  # noqa: BLE001 - the test wants to see any escape
            out["exc"] = repr(exc)
        out["t"] = time.time() - t
    th = threading.Thread(target=go, daemon=True)
    th.start()
    th.join(5)
    assert not th.is_alive(), "the loader is still running"
    assert "exc" not in out, out["exc"]
    assert out["t"] < 2
    return out["r"]


def _bomb():
    lines = ["a0: &a0 [x,x,x,x,x,x,x,x,x,x]"]
    lines += [f"a{i}: &a{i} [" + ",".join([f"*a{i - 1}"] * 10) + "]" for i in range(1, 10)]
    return "\n".join(lines) + "\n"


HOSTILE = {
    "alias_bomb": _bomb(),
    "deep_nesting": "x: " + "[" * 3000 + "]" * 3000 + "\n",
    "deep_mapping": "".join(" " * i + "a:\n" for i in range(1500)) + " " * 1500 + "b: 1\n",
    "deep_flow_mapping": "x: " + "{a: " * 1500 + "1" + "}" * 1500 + "\n",
    "deep_but_legal_yaml": "x: " + "[" * 40 + "]" * 40 + "\n",
    "many_nodes": "x: [" + ",".join(["1"] * 20000) + "]\n",
    "huge_int": "x: " + "9" * 6000 + "\n",
    "alias": "a: &x [1]\nb: *x\n",
    "anchor_only": "a: &x [1]\n",
    "merge_keys": "a: {b: 1}\nc:\n  <<: {b: 2}\n",
    "python_tag": "x: !!python/object/apply:os.system ['echo hi']\n",
    "custom_tag": "x: !thing 1\n",
}


@pytest.mark.parametrize("name", HOSTILE)
def test_hostile_yaml_is_refused_fast_and_never_raises(data, name):
    data.write_text(HOSTILE[name], encoding="utf-8")
    o = _fast(data)
    assert o["status"] == "refused" and not o["data"], name


def test_a_refused_file_never_breaks_the_api(api, data):
    data.write_text(HOSTILE["alias_bomb"], encoding="utf-8")
    r = api.get(f"/api/vehicles/{REAL_VEHICLE}/record")
    assert r.status_code == 200 and r.json()["overlay"]["status"] == "refused"
    assert api.get("/api/wizard").status_code == 200
    data.write_text(HOSTILE["deep_nesting"], encoding="utf-8")
    assert api.get(f"/api/vehicles/{REAL_VEHICLE}/record").json()["overlay"]["status"] == "refused"
    assert api.get("/api/wizard").json()["steps"][3]["evidence"]["overlay"] == "refused"
    store = api.app.state.runner.store
    assert Queries(store).owner_context(REAL_VEHICLE) is None
    Assistant(store).context(REAL_VEHICLE, None, "battery", 16000)  # must not raise
