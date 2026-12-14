"""Fill-up tracking: economy chain, validation, spend decomposition, storage, API and seeding.

Every number here is SYNTHETIC. The 50 -> 300 spend fixtures are arithmetic examples, not anyone's data.
"""
import datetime as dt
import math

import pytest
from fastapi.testclient import TestClient

from rangerdanger import fuel
from rangerdanger.api.app import create_app
from rangerdanger.pipeline import Runner
from rangerdanger.queries import Queries
from rangerdanger.store import Store

TODAY = dt.date(2026, 12, 13)
URL = "http://127.0.0.1:8420"


def fill(n, date, odo, vol, full=True, cost=None, missed=False):
    return {"id": f"FIL-{n:06d}", "n": n, "date": date, "odometer_km": odo, "volume_l": vol, "total_cost": cost,
            "full_tank": full, "missed_before": missed}


def values(fills):
    return [(i["fill_id"], i["status"], i["l_per_100km"]) for i in fuel.intervals(fills)]


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "t.db")


def add(store, vid="ranger-2004", **kw):
    base = {"date": "2026-11-01", "odometer_km": 1000.0, "volume_l": 40.0, "today": TODAY}
    return fuel.record_fillup(store, vid, **(base | kw))


# -- chain logic

def test_first_full_fill_has_no_value_then_interval():
    iv = fuel.intervals([fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-10", 1500, 50)])
    assert iv[0]["status"] == "none" and "first full" in iv[0]["reason"]
    assert iv[1]["status"] == "ok" and iv[1]["distance_km"] == 500 and iv[1]["fuel_l"] == 50
    assert iv[1]["l_per_100km"] == 10.0


def test_each_interval_starts_at_the_previous_full_fill():
    f = [fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-10", 1500, 50), fill(3, "2026-01-20", 1900, 60)]
    iv = fuel.intervals(f)[2]
    assert iv["from_fill_id"] == "FIL-000002" and iv["distance_km"] == 400 and iv["l_per_100km"] == 15.0


def test_partial_fills_accumulate_into_the_next_full_fill():
    f = [fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-05", 1200, 10, full=False),
         fill(3, "2026-01-08", 1350, 15, full=False), fill(4, "2026-01-10", 1500, 25)]
    iv = fuel.intervals(f)
    assert [i["fill_id"] for i in iv] == ["FIL-000001", "FIL-000004"]  # partial fills have no entry of their own
    assert iv[1]["fuel_l"] == 50 and iv[1]["distance_km"] == 500 and iv[1]["from_fill_id"] == "FIL-000001"


def test_missed_before_breaks_the_chain_and_restarts():
    f = [fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-10", 1500, 50),
         fill(3, "2026-01-20", 2200, 60, missed=True), fill(4, "2026-01-30", 2700, 50)]
    iv = fuel.intervals(f)
    assert iv[2]["status"] == "none" and "not logged" in iv[2]["reason"]
    assert iv[3]["status"] == "ok" and iv[3]["distance_km"] == 500 and iv[3]["fuel_l"] == 50


def test_missed_flag_on_a_partial_fill_drops_its_litres_from_the_next_interval():
    f = [fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-05", 1200, 10, full=False, missed=True),
         fill(3, "2026-01-10", 1500, 50)]
    assert values(f)[-1][1:] == ("none", None)


def test_odometer_not_increasing_gives_no_value():
    f = [fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-02", 1000, 30)]
    assert "does not increase" in fuel.intervals(f)[1]["reason"]
    assert values([fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-02", 900, 30)])[1][1] == "none"


def test_input_order_does_not_matter_and_empty_is_fine():
    f = [fill(2, "2026-01-10", 1500, 50), fill(1, "2026-01-01", 1000, 40)]
    assert values(f)[1][2] == 10.0 and fuel.intervals([]) == []


def test_cost_fields_exist_only_when_every_fill_has_a_cost():
    f = [fill(1, "2026-01-01", 1000, 40, cost=40), fill(2, "2026-01-05", 1200, 10, full=False, cost=None),
         fill(3, "2026-01-11", 1500, 40, cost=40)]
    iv = fuel.intervals(f)[1]
    assert iv["cost"] is None and iv["cost_per_km"] is None and iv["cost_per_day"] is None
    f[1]["total_cost"] = 12.0
    iv = fuel.intervals(f)[1]
    assert iv["cost"] == 52.0 and iv["cost_per_km"] == pytest.approx(52 / 500) and iv["cost_per_day"] == pytest.approx(52 / 10)


def test_same_day_interval_has_no_cost_per_day_and_no_division_error():
    f = [fill(1, "2026-01-01", 1000, 40, cost=40), fill(2, "2026-01-01", 1400, 40, cost=40)]
    iv = fuel.intervals(f)[1]
    assert iv["status"] == "ok" and iv["cost_per_day"] is None and iv["cost_per_km"] == pytest.approx(0.1)


# -- units

def test_economy_conversions_use_the_same_numbers():
    e = fuel.economy(100.0, 10.0)
    assert e["l_per_100km"] == 10.0
    assert e["mpg_us"] == pytest.approx(23.5214583, rel=1e-8)
    assert e["mpg_us"] * e["l_per_100km"] == pytest.approx(235.214583333, rel=1e-9)
    assert fuel.economy(160.9344, 3.785411784)["mpg_us"] == pytest.approx(100.0, rel=1e-12)  # 100 miles on one US gallon
    assert fuel.economy(0, 5) is None and fuel.economy(5, 0) is None and fuel.economy(-1, 5) is None


def test_implausible_economy_is_kept_but_flagged():
    low = fuel.intervals([fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-02", 1010, 40)])[1]  # 10 km on 40 L
    high = fuel.intervals([fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-02", 1900, 10)])[1]  # 111 mpg
    ok = fuel.intervals([fill(1, "2026-01-01", 1000, 40), fill(2, "2026-01-02", 1500, 40)])[1]
    assert low["status"] == "ok" and low["suspect"] and "typo" in low["suspect_reason"]
    assert high["suspect"] and not ok["suspect"] and ok["suspect_reason"] is None


# -- validation

def test_backwards_odometer_rejected(store):
    add(store, date="2026-11-01", odometer_km=1000)
    with pytest.raises(ValueError, match="lower than"):
        add(store, date="2026-11-05", odometer_km=900)
    with pytest.raises(ValueError, match="higher than"):  # back-dated entry above a later one
        add(store, date="2026-10-20", odometer_km=1100)
    with pytest.raises(ValueError, match="equals"):
        add(store, date="2026-11-09", odometer_km=1000)
    add(store, date="2026-11-01", odometer_km=1000)  # same day, same reading: a double entry is allowed
    assert store.one("SELECT COUNT(*) n FROM fillups")["n"] == 2


@pytest.mark.parametrize("kw,msg", [({"date": "2026-12-15"}, "future"), ({"date": "1989-12-31"}, "1990"),
                                    ({"volume_l": 0}, "volume"), ({"volume_l": 150.5}, "volume"),
                                    ({"total_cost": 0}, "total_cost"), ({"total_cost": -3}, "total_cost"),
                                    ({"odometer_km": -1}, "odometer")])
def test_bad_values_rejected(store, kw, msg):
    with pytest.raises(ValueError, match=msg):
        add(store, **kw)
    assert store.one("SELECT COUNT(*) n FROM fillups")["n"] == 0


def test_tomorrow_and_unknown_cost_are_accepted(store):
    add(store, date="2026-12-14", total_cost=None)
    assert store.one("SELECT total_cost FROM fillups")["total_cost"] is None


def test_hostile_note_is_stripped_and_capped(store):
    add(store, note="ok\x00\x1b[31m\u202eevil\n" + "x" * 500, fuel_grade="9\u200b1")
    r = store.one("SELECT note, fuel_grade FROM fillups")
    assert not any(c in r["note"] for c in "\x00\x1b\u202e\n") and len(r["note"]) <= fuel.NOTE_CAP
    assert r["fuel_grade"] == "91"


def test_synthetic_label_comes_from_the_vehicle(store):
    add(store, vid="sim-ranger")
    add(store, vid="ranger-2004")
    assert [r["synthetic"] for r in store.rows("SELECT vehicle_id, synthetic FROM fillups ORDER BY n")] == [1, 0]
    with pytest.raises(KeyError):
        add(store, vid="nope")


def test_fillup_raises_the_vehicle_odometer_but_never_lowers_it(store):
    add(store, odometer_km=5000)
    assert store.one("SELECT odometer_km o FROM vehicles WHERE id='ranger-2004'")["o"] == 5000
    store.update("vehicles", "ranger-2004", key="id", odometer_km=9000)
    add(store, date="2026-11-20", odometer_km=5100)
    assert store.one("SELECT odometer_km o FROM vehicles WHERE id='ranger-2004'")["o"] == 9000


def test_delete_all_data_removes_only_that_vehicles_fillups(store):
    add(store, vid="sim-ranger")
    add(store, vid="ranger-2004")
    store.delete_all_data("ranger-2004")
    assert [r["vehicle_id"] for r in store.rows("SELECT vehicle_id FROM fillups")] == ["sim-ranger"]


# -- monthly

def test_monthly_table_flags_and_distance():
    f = [fill(1, "2026-01-20", 1000, 40, cost=40), fill(2, "2026-02-03", 1400, 40, cost=44),
         fill(3, "2026-02-24", 2000, 60, cost=66), fill(4, "2026-04-02", 2500, 50, cost=55)]
    m = {x["month"]: x for x in fuel.monthly(f)}
    assert m["2026-01"]["incomplete"] and m["2026-01"]["distance_km"] is None  # one fill, no earlier month
    assert m["2026-02"]["distance_km"] == 1000 and m["2026-02"]["spend"] == 110 and not m["2026-02"]["incomplete"]
    assert m["2026-02"]["avg_price_per_l"] == pytest.approx(1.1) and m["2026-02"]["l_per_100km"] == 10.0
    assert m["2026-04"]["distance_km"] is None and "2026-03" in m["2026-04"]["distance_note"]  # a gap month
    f[1]["total_cost"] = None
    m = {x["month"]: x for x in fuel.monthly(f)}
    assert m["2026-02"]["spend"] is None and m["2026-02"]["avg_price_per_l"] == pytest.approx(1.1)
    f[2]["missed_before"] = True
    assert fuel.monthly(f)[1]["incomplete"] and fuel.monthly(f)[1]["distance_km"] is None


# -- decomposition

def period(distance, price, per_km):
    litres = distance * per_km
    return {"distance_km": distance, "litres": litres, "spend": litres * price}


def test_decomposition_is_exactly_additive():
    for a, b in [(period(500, 1.0, .1), period(900, 1.3, .12)), (period(900, 1.3, .12), period(500, 1.0, .1)),
                 (period(1, 9, 3), period(7e5, .01, .0001)), (period(500, 1, .1), period(500, 1, .1))]:
        d = fuel.decompose(a, b)
        assert d["status"] == "ok"
        assert sum(x["contribution"] for x in d["factors"].values()) == pytest.approx(b["spend"] - a["spend"], abs=1e-9)
        assert d["spend_change"] == pytest.approx(b["spend"] - a["spend"], abs=1e-12)


def test_unchanged_spend_attributes_nothing_and_does_not_divide_by_zero():
    d = fuel.decompose(period(500, 1, .1), period(500, 1, .1))
    assert d["spend_change"] == 0 and d["dominant"] is None and not d["mixed"]
    assert all(x["contribution"] == 0 and x["share"] is None for x in d["factors"].values())


@pytest.mark.parametrize("bad", [None, 0, -5, math.nan, math.inf, True])
def test_unknown_factor_refuses_to_attribute(bad):
    a = period(500, 1, .1)
    for key in ("distance_km", "litres", "spend"):
        d = fuel.decompose(a, a | {key: bad})
        assert d["status"] == "unknown" and d["spend_change"] is None
        assert set(d["factors"].values()) == {"unknown"} and d["missing"] and d["dominant"] is None
        assert all(e["evidence"] != "supported by data" for e in d["explanations"][:3])
    assert fuel.decompose({}, {})["status"] == "unknown"


# Synthetic fixture: spend 50 -> 300 (6x) under three different stories.
BASE = period(500, 1.0, .1)  # 500 km, $1/L, 10 L/100 km -> $50


def test_fixture_six_times_the_distance_is_distance():
    d = fuel.decompose(BASE, period(3000, 1.0, .1))
    assert BASE["spend"] == pytest.approx(50) and d["spend_change"] == pytest.approx(250)
    assert d["dominant"] == "distance" and d["factors"]["distance"]["share"] == pytest.approx(1)
    assert d["factors"]["price"]["contribution"] == pytest.approx(0, abs=1e-9)
    ev = {e["cause"]: e["evidence"] for e in d["explanations"]}
    assert ev["More driving"] == "supported by data" and ev["Higher fuel price"] == "contradicted by data"
    assert ev["Worse fuel economy (litres per km)"] == "contradicted by data"


def test_fixture_six_times_worse_economy_is_economy():
    d = fuel.decompose(BASE, period(500, 1.0, .6))
    assert d["dominant"] == "economy" and d["factors"]["economy"]["share"] == pytest.approx(1)
    ev = {e["cause"]: e["evidence"] for e in d["explanations"]}
    assert ev["Worse fuel economy (litres per km)"] == "supported by data" and ev["More driving"] == "contradicted by data"
    assert ev["A mechanical cause of worse economy"] == "none yet"  # numbers alone never confirm a fault


def test_fixture_double_price_and_triple_distance_is_shared():
    d = fuel.decompose(BASE, period(1500, 2.0, .1))
    assert d["spend_change"] == pytest.approx(250)
    assert d["factors"]["distance"]["share"] == pytest.approx(math.log(3) / math.log(6))
    assert d["factors"]["price"]["share"] == pytest.approx(math.log(2) / math.log(6))
    assert d["dominant"] == "distance" and abs(d["factors"]["economy"]["contribution"]) < 1e-9
    assert {e["cause"]: e["evidence"] for e in d["explanations"]}["Higher fuel price"] == "supported by data"


def test_decomposition_always_carries_the_limits():
    d = fuel.decompose({}, {})
    assert len(d["what_this_cannot_tell_you"]) >= 4 and "leak" in " ".join(d["what_this_cannot_tell_you"])


def test_spend_arithmetic():
    r = fuel.spend_arithmetic(50, 300, 1.25, l_per_100km=10)
    assert r["ratio"] == 6 and r["litres_before"] == 40 and r["litres_after"] == 240 and r["extra_litres"] == 200
    assert r["km_before"] == 400 and r["km_after"] == 2400
    assert fuel.spend_arithmetic(50, 300, 0)["litres_after"] is None
    assert fuel.spend_arithmetic(0, 300, 1)["ratio"] is None


# -- report, seeding, API

def test_seed_is_synthetic_idempotent_and_tells_a_story(store):
    r = Runner(store)
    r._seed_fillups()
    r._seed_fillups()
    rows = store.rows("SELECT * FROM fillups")
    assert len(rows) == 25 and {x["vehicle_id"] for x in rows} == {"sim-ranger"} and {x["synthetic"] for x in rows} == {1}
    assert any(not x["full_tank"] for x in rows) and sum(x["missed_before"] for x in rows) == 1
    rep = Queries(store).fuel("sim-ranger")
    assert rep["synthetic"] is True and rep["decomposition"]["status"] == "ok"
    assert rep["decomposition"]["spend_change"] > 0 and rep["data_gaps"]
    assert store.one("SELECT COUNT(*) n FROM fillups WHERE vehicle_id='ranger-2004'")["n"] == 0
    assert Queries(store).fuel("ranger-2004")["fills"] == []


def test_report_with_nothing_logged_has_gaps_not_numbers(store):
    rep = Queries(store).fuel("ranger-2004")
    assert rep["fills"] == [] and rep["summary"]["l_per_100km"] is None and rep["synthetic"] is False
    assert rep["decomposition"]["status"] == "unknown" and rep["data_gaps"]


def test_report_explicit_months_and_bad_input(store):
    Runner(store)._seed_fillups()
    q = Queries(store)
    with pytest.raises(ValueError):
        q.fuel("sim-ranger", "2026-13", "2026-01")
    with pytest.raises(ValueError):
        q.fuel("sim-ranger", "2026-01", None)
    rep = q.fuel("sim-ranger", "1999-01", "1999-02")
    assert rep["decomposition"]["status"] == "unknown" and any("1999-01" in g for g in rep["data_gaps"])
    with pytest.raises(KeyError):
        q.fuel("nobody")


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(Store(tmp_path / "t.db")), base_url=URL) as c:
        yield c


def post(c, **kw):
    body = {"vehicle_id": "ranger-2004", "date": "2026-11-01", "odometer_km": 1000, "volume_l": 40} | kw
    return c.post("/api/fillups", json=body)


def test_api_round_trip(api):
    r = post(api)
    assert r.status_code == 200 and r.json()["id"] == "FIL-000001" and r.json()["economy"]["status"] == "none"
    r2 = post(api, date="2026-11-10", odometer_km=1500, volume_l=50, total_cost=60).json()
    assert r2["economy"]["status"] == "ok" and r2["economy"]["l_per_100km"] == 10.0 and r2["odometer_km"] == 1500
    g = api.get("/api/vehicles/ranger-2004/fuel").json()
    assert [f["id"] for f in g["fills"]] == ["FIL-000001", "FIL-000002"]
    assert g["synthetic"] is False and g["units"]["setting"] == "metric" and g["summary"]["fills"] == 2
    assert set(g) >= {"fills", "intervals", "months", "summary", "decomposition", "data_gaps", "caution"}
    assert api.delete("/api/fillups/FIL-000001").json() == {"deleted": "FIL-000001"}
    assert len(api.get("/api/vehicles/ranger-2004/fuel").json()["fills"]) == 1


def test_api_errors(api):
    assert post(api, vehicle_id="nope").status_code == 404
    assert post(api, volume_l=0).status_code == 422
    assert post(api, volume_l=151).status_code == 422
    assert post(api, date="2026-02-30").status_code == 422
    assert post(api, date="2999-01-01").status_code == 422
    assert post(api, total_cost=0).status_code == 422
    assert post(api, note="x" * 201).status_code == 422
    assert post(api).status_code == 200 and post(api, date="2026-11-05", odometer_km=500).status_code == 422
    assert api.delete("/api/fillups/FIL-000099").status_code == 404
    assert api.delete("/api/fillups/MNT-000001").status_code == 404
    assert api.delete("/api/fillups/abc").status_code == 404
    assert api.get("/api/vehicles/nope/fuel").status_code == 404
    assert api.get("/api/vehicles/ranger-2004/fuel", params={"a": "2026-1", "b": "2026-02"}).status_code == 422


def test_synthetic_vehicle_through_the_api_is_labelled(api):
    assert post(api, vehicle_id="sim-ranger").json()["synthetic"] is True
    assert post(api).json()["synthetic"] is False
