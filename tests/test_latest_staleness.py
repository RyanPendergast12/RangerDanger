"""queries.latest(): data from a dead adapter must not read as valid just because every signal stopped together."""
from datetime import UTC, datetime, timedelta

import pytest

from rangerdanger.queries import Queries
from rangerdanger.store import REAL_VEHICLE, Store, now_iso


def make(tmp_path, status="running", reason=None, started=None):
    store = Store(tmp_path / "t.db")
    n = store.insert("sessions", vehicle_id=REAL_VEHICLE, started_at=started or now_iso(), status=status,
                     source="x", synthetic=0, summary={"end_reason": reason} if reason else {})
    for t in range(11):
        for sig, v in (("rpm", 800.0), ("coolant_temp", 90.0)):
            store.insert("samples", session=n, t=float(t), signal=sig, value=v)
    return store


def test_a_running_session_whose_signals_all_stopped_goes_stale(tmp_path):
    t0 = datetime.now(UTC)
    store = make(tmp_path, started=t0.isoformat())
    q = Queries(store)
    q.now = lambda: t0 + timedelta(seconds=12)
    assert q.latest(REAL_VEHICLE)["signals"]["rpm"]["validity"] == "valid"
    q.now = lambda: t0 + timedelta(seconds=125)
    sig = q.latest(REAL_VEHICLE)["signals"]
    assert sig["rpm"]["validity"] == sig["coolant_temp"]["validity"] == "stale"
    assert sig["rpm"]["age_s"] > 100
    assert sig["fuel_level"]["validity"] == "no_data"  # never had a value: not stale, not valid


@pytest.mark.parametrize("reason", ["adapter_unsafe", "port_busy", "vehicle_stopped_answering", "never_connected"])
def test_a_session_that_ended_badly_is_stale_with_the_reason(tmp_path, reason):
    store = make(tmp_path, status="finished", reason=reason)
    out = Queries(store).latest(REAL_VEHICLE)
    assert out["end_reason"] == reason
    assert out["signals"]["rpm"]["validity"] == "stale" and out["signals"]["rpm"]["end_reason"] == reason
    assert out["signals"]["rpm"]["age_s"] < 30  # the old rule alone would have called it valid
    assert out["signals"]["fuel_level"]["validity"] == "no_data" and "end_reason" not in out["signals"]["fuel_level"]


def test_a_normal_end_is_not_marked_stale_by_its_reason(tmp_path):
    out = Queries(make(tmp_path, status="finished", reason="completed")).latest(REAL_VEHICLE)
    assert out["signals"]["rpm"]["validity"] == "valid" and out["end_reason"] == "completed"
