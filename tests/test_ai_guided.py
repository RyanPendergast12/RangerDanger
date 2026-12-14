"""Playbook access, guided checks, baseline comparison and the 8087 socket guard."""
import socket

import pytest
from fastapi.testclient import TestClient

from rangerdanger.api.app import create_app
from rangerdanger.pipeline import Runner
from rangerdanger.queries import Queries
from rangerdanger.store import Store

URL = "http://127.0.0.1:8420"


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "t.db")
    Runner(s).seed_history()
    return s


def test_playbook_endpoints_list_and_detail(store):
    with TestClient(create_app(store), base_url=URL) as c:
        books = {b["id"]: b for b in c.get("/api/playbooks").json()}
        assert {"electrical", "fuel_expenditure"} <= set(books)
        assert books["fuel_expenditure"]["opens_investigation"] is False and books["electrical"]["summary"]
        d = c.get("/api/playbooks/fuel_expenditure").json()
        assert d["cannot_show"] and d["safety"] and "never" in d["ranking_note"].lower() or "diagnosis" in d["ranking_note"]
        h = d["hypotheses"][0]
        assert h["id"] == "distance_or_price" and h["verify"][0]["kind"] == "RECORDS"
        assert "score" not in h and "prior" not in h  # scores are not probabilities and are not shown here
        assert c.get("/api/playbooks/nope").status_code == 404


def test_guided_checks_give_no_verdict_and_list_missing_evidence(store):
    q = Queries(store)
    for topic in ("electrical", "fuel"):
        g = q.guided_check("sim-ranger", topic)
        assert g["verdict"] is None and g["synthetic"] and any("SYNTHETIC" in x for x in g["labels"])
        assert g["missing_evidence"] and g["next_checks"][0]["order"] == 1
        assert all(h["uses"] for h in g["playbook"]["hypotheses"])
    e = q.guided_check("ranger-2004", "electrical")
    assert any("No external logger" in m for m in e["missing_evidence"])
    assert any("No session" in m for m in e["missing_evidence"])
    assert any("SYNTHETIC" in m for m in q.guided_check("sim-ranger", "electrical")["missing_evidence"])
    f = q.guided_check("ranger-2004", "fuel")
    assert any("No fill-ups" in m for m in f["missing_evidence"]) and "not economy" in f["snapshot"]["economy_note"]
    assert f["next_checks"][0]["kind"] == "SAFETY"
    with pytest.raises(ValueError):
        q.guided_check("sim-ranger", "brakes")


def test_guided_electrical_labels_logger_and_owner_data(store, monkeypatch):
    from rangerdanger import vehicle_record
    s = store.one("SELECT n FROM sessions WHERE vehicle_id='sim-ranger' ORDER BY n DESC LIMIT 1")["n"]
    store.insert("imports", session=s, kind="logger_voltage", signal="logger_voltage", file_name="x<b>.csv", sha256="a",
                 imported_at="2026-01-01", format="csv", device="scope", channel="A", unit_original="V",
                 scale_to_volts=1, samples=1, t_src_first=0, t_src_last=1, interval_s=1, rate_hz=1,
                 max_interval_dev=0, offset_s=0, aligned=0, synthetic=1)
    g = Queries(store).guided_check("sim-ranger", "electrical")
    imp = next(i for i in g["snapshot"]["logger_imports"] if i["file_name"] == "x<b>.csv")
    assert "NOT ALIGNED" in imp["label"] and "SYNTHETIC" in imp["label"] and "never used by rules" in imp["label"]
    assert any("NOT ALIGNED" in m for m in g["missing_evidence"])
    monkeypatch.setattr(vehicle_record, "load_overlay", lambda *a, **k: {
        "status": "loaded", "example": False, "message": "", "data": {"battery": {"model": "X"}}})
    real = Queries(store).guided_check("ranger-2004", "electrical")
    assert real["snapshot"]["owner_reported_label"].startswith("OWNER-REPORTED")


def test_guided_endpoint_and_tool_shape(store):
    with TestClient(create_app(store), base_url=URL) as c:
        assert c.get("/api/vehicles/sim-ranger/guided/electrical").json()["topic"] == "electrical"
        assert c.get("/api/vehicles/sim-ranger/guided/fuel").json()["snapshot"]["fuel"]["summary"]
        assert c.get("/api/vehicles/sim-ranger/guided/brakes").status_code == 422


def test_compare_carries_labels_and_baseline_needs_enough_sessions(store):
    q = Queries(store)
    ids = [s["id"] for s in q.sessions("sim-ranger")]
    c = q.compare(ids[-1], ids[-2])
    assert c["sessions"]["a"]["synthetic"] is True and any("SYNTHETIC" in w for w in c["warnings"])
    b = q.compare_to_baseline(ids[0])
    assert b["synthetic"] and b["baseline_sessions"] >= 0 and "note" in b


def test_the_8087_guard_fails_loudly(no_local_ai_server):
    s = socket.socket()
    with pytest.raises(AssertionError, match="8087"):
        s.connect(("127.0.0.1", 8087))
    with pytest.raises(AssertionError, match="8087"):
        socket.create_connection(("localhost", 8087))
    s.close()
    no_local_ai_server.clear()  # the guard recorded the attempts above on purpose; this test is the proof


def test_demo_vehicle_electrical_check_lists_the_seeded_synthetic_logger_import(store):
    """The demo logger trace sits on an older session; the check must still find it."""
    g = Queries(store).guided_check("sim-ranger", "electrical")
    imps = g["snapshot"]["logger_imports"]
    assert imps, "the seeded synthetic logger import was not listed"
    label = imps[0]["label"]
    assert "SYNTHETIC" in label and ("aligned" in label or "NOT ALIGNED" in label) and "never used by rules" in label
