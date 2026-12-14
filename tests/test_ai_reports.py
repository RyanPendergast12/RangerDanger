"""Report additions: provenance sections, escaping, and the private flag."""
import pytest

from rangerdanger import reports, vehicle_record
from rangerdanger.pipeline import Runner
from rangerdanger.queries import Queries
from rangerdanger.store import Store

SECRET = "OVERLAY-SECRET-XYZ"
BAD = "<img src=x onerror=alert(1)>"


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "t.db")
    Runner(s).seed_history()
    sid = s.one("SELECT n FROM sessions WHERE vehicle_id='sim-ranger' ORDER BY n DESC LIMIT 1")["n"]
    s.insert("imports", session=sid, kind="logger_voltage", signal="logger_voltage", file_name=BAD, sha256="q",
             imported_at="2026-01-01", format="csv", device=BAD, channel="A", unit_original="V", scale_to_volts=1,
             samples=1, t_src_first=0, t_src_last=1, interval_s=1, rate_hz=1, max_interval_dev=0, offset_s=0,
             aligned=0, synthetic=1)
    s.insert("fillups", vehicle_id="sim-ranger", date="2026-01-01", odometer_km=1, volume_l=10, total_cost=20,
             full_tank=1, note=BAD, synthetic=1)
    return s


def sections(r):
    return {s["heading"]: s for s in r["sections"]}


def test_vehicle_report_has_provenance_sections(store):
    r = reports.build(Queries(store), vehicle_id="sim-ranger")
    heads = " | ".join(sections(r))
    for h in ("Data origin", "Telemetry coverage", "Adapter", "External logger recordings", "Fuel log",
              "Missing evidence", "Suggested next checks"):
        assert h in heads, h
    logger = sections(r)["External logger recordings (separate source, never used by rules)"]["content"]
    assert any("NOT ALIGNED" in row and "SYNTHETIC" in row for row in logger[1:])
    assert "SYNTHETIC" in sections(r)["Data origin"]["content"]
    assert r["synthetic"]


def test_real_vehicle_report_says_firmware_not_readable_and_unknown_coverage(tmp_path):
    r = reports.build(Queries(Store(tmp_path / "t.db")), vehicle_id="ranger-2004")
    adapter = dict(sections(r)["Adapter"]["content"][1:])
    assert adapter["Firmware"] == "not readable" and adapter["Identity"] == "not identified yet"
    assert "Real vehicle record" in sections(r)["Data origin"]["content"]


def test_html_and_markdown_escape_logger_and_fuel_text(store):
    r = reports.build(Queries(store), vehicle_id="sim-ranger")
    assert "<img" not in reports.html(r) and "<img" not in reports.markdown(r)
    s = sections(r)["Fuel log (hand-logged; expenditure is not economy)"]["content"]
    assert BAD not in str(s)  # fill-up notes are never copied into a report


def test_session_and_investigation_reports_carry_the_extras(store):
    q = Queries(store)
    inv = q.investigations("sim-ranger")[0]["id"]
    sid = q.sessions("sim-ranger", 1)[0]["id"]
    for kw in ({"investigation": inv}, {"session": sid}):
        r = reports.build(q, vehicle_id="sim-ranger", **kw)
        assert "Data origin" in sections(r) and "Adapter" in sections(r)


def test_owner_overlay_is_left_out_unless_include_private(store, monkeypatch):
    monkeypatch.setattr(vehicle_record, "load_overlay", lambda *a, **k: {
        "status": "loaded", "example": False, "message": "",
        "data": vehicle_record._shape({"battery": {"model": SECRET, "rated_cca": 1}})})
    q = Queries(store)
    for fmt in (reports.markdown, reports.html):
        assert SECRET not in fmt(reports.build(q, vehicle_id="ranger-2004"))
    priv = reports.build(q, vehicle_id="ranger-2004", include_private=True)
    head = next(h for h in sections(priv) if h.startswith("Owner-reported"))
    assert "OWNER-REPORTED" in head and SECRET in str(sections(priv)[head]["content"])
