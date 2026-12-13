"""External logger import: validation, atomic writes, provenance, alignment, cascades and read paths.

Every file here is generated at test time from the SYNTHETIC trace; shapes follow
docs/research/PICOSCOPE-CSV-FORMATS.md, which could not verify a real export.
"""
import re
import sqlite3
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rangerdanger import cli, config
from rangerdanger import logger_import as li
from rangerdanger.api.app import create_app
from rangerdanger.pipeline import Runner, evaluate_recording, summarize
from rangerdanger.queries import Queries
from rangerdanger.simulator.logger_trace import VARIANTS, trace, write_csv
from rangerdanger.store import Store


def new_session(store, synthetic=1, status="finished", started="2026-01-01T00:00:00+00:00"):
    return store.insert("sessions", vehicle_id="sim-ranger" if synthetic else "ranger-2004", started_at=started,
                        status=status, source="test", synthetic=synthetic)


def counts(store):
    return tuple(store.one(f"SELECT COUNT(*) n FROM {t}")["n"] for t in ("imports", "logger_samples", "events", "audit"))


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "t.db")


def text_file(tmp_path, body, name="x.csv", encoding="utf-8"):
    path = tmp_path / name
    path.write_bytes(body.encode(encoding) if isinstance(body, str) else body)
    return path


GOOD = "Time,Channel A\n(ms),(mV)\n\n0,12000\n1,12010\n2,11990\n"


def test_import_round_trip_offset_and_provenance(store, tmp_path):
    s = new_session(store)
    file = write_csv(tmp_path / "trace.csv", "ms_mV")
    r = li.import_csv(store, file, s, offset_s=5.0, device="PicoScope 2204A", channel="Channel A")
    assert (r["samples"], r["rate_hz"], r["aligned"], r["synthetic"], r["device"]) == (4000, pytest.approx(1000), 1, True,
                                                                                         "PicoScope 2204A")
    row = store.one("SELECT * FROM imports")
    assert row["file_name"] == "trace.csv" and "\\" not in row["file_name"] and "/" not in row["file_name"]
    assert len(row["sha256"]) == 64 and row["unit_original"] == "mV" and row["scale_to_volts"] == 1e-3
    assert row["max_interval_dev"] < 1e-9 and row["offset_s"] == 5.0 and row["synthetic"] == 1
    # exact original timestamps and values, nothing resampled or rounded
    stored = store.rows("SELECT seq, t_src, value FROM logger_samples ORDER BY seq")
    assert [x["seq"] for x in stored] == list(range(4000))
    for x, (t_us, mv) in zip(stored, trace(), strict=True):
        assert x["t_src"] == pytest.approx(t_us * 1e-6, abs=1e-12) and x["value"] == pytest.approx(mv / 1000, abs=1e-12)
    assert stored[0]["t_src"] == pytest.approx(-0.5)
    ev = store.one("SELECT * FROM events WHERE kind='logger_import'")
    assert ev["data"]["rows"] == 4000 and ev["data"]["file_name"] == "trace.csv" and ev["data"]["sha256"] == row["sha256"]
    assert store.one("SELECT detail FROM audit WHERE kind='logger_import'")
    # offset is applied at read time; re-aligning is metadata only
    q = Queries(store)
    sid = r["session_id"]
    series = q.telemetry(sid, ["logger_voltage"], points=10000)["series"]["logger_voltage"]
    assert series["t"][0] == pytest.approx(4.5) and series["external"] and series["synthetic"] and series["aligned"]
    before = store.rows("SELECT * FROM logger_samples ORDER BY seq")
    li.realign(store, row["n"], -2.0)
    assert store.rows("SELECT * FROM logger_samples ORDER BY seq") == before
    series = q.telemetry(sid, ["logger_voltage"], points=10000)["series"]["logger_voltage"]
    assert series["t"][0] == pytest.approx(-2.5)
    info = q.imports(sid)[0]
    assert info["id"] == "IMP-000001" and info["session"] == sid and info["synthetic"] is True
    assert info["t_first"] == pytest.approx(-2.5) and info["aligned"] is True
    assert not any("overlap" in w for w in info["warnings"])
    li.realign(store, row["n"], -10.0)  # the session has no samples (duration 0), so this ends before it starts
    assert any("overlap" in w for w in q.imports(sid)[0]["warnings"])
    assert store.one("SELECT detail FROM audit WHERE kind='logger_realign'")


def test_real_session_import_is_not_synthetic_and_unaligned_is_flagged(store, tmp_path):
    s = new_session(store, synthetic=0)
    r = li.import_csv(store, text_file(tmp_path, GOOD), s)
    assert r["synthetic"] is False and r["aligned"] == 0 and r["device"] == "unknown"
    assert any("NOT ALIGNED" in w for w in r["warnings"])
    assert Queries(store).imports(r["session_id"])[0]["aligned"] is False


def test_format_variants_give_identical_volts(store, tmp_path):
    seen = []
    for i, variant in enumerate(VARIANTS):
        s = new_session(store)
        li.import_csv(store, write_csv(tmp_path / f"{variant}.csv", variant), s)
        seen.append(store.rows("SELECT t_src, value FROM logger_samples WHERE import_id=? ORDER BY seq", i + 1))
    for other in seen[1:]:
        for a, b in zip(seen[0], other, strict=True):
            assert a["t_src"] == pytest.approx(b["t_src"], abs=1e-9) and a["value"] == pytest.approx(b["value"], abs=1e-9)


@pytest.mark.parametrize("body,needle", [
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,nan\n2,12000\n", "line 5"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,Infinity\n2,12000\n", "line 5"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,-inf\n2,12000\n", "line 5"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,abc\n2,12000\n", "line 5"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n2,12000\n1,12000\n", "line 6"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,12000\n1,12000\n", "line 6"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n", "at least 2"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,12000,5\n", "line 5"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,\n", "line 5"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n1,100000\n", "line 5"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12000\n\n1,12000\n", "line 5"),
    ("", "empty"),
    ("Time,Channel A\n(ms),(mV)\n\n", "numeric"),
    ("Time,Channel A\n0,12000\n1,12000\n", "time unit"),
    ("Time (ms),Channel A\n0,12000\n1,12000\n", "voltage unit"),
    ("Time,Channel A,Channel B\n(ms),(mV),(mV)\n\n0,12000,1\n1,12000,1\n", "--channel"),
    ("Time,Channel A\n(min),(mV)\n\n0,12000\n1,12000\n", "time unit"),
    ("Time,Channel A\n(ms),(mV)\n\n0,12,5\n1,12,5\n", "columns"),
])
def test_rejections_write_nothing(store, tmp_path, body, needle):
    s = new_session(store)
    before = counts(store)
    with pytest.raises(li.ImportRejected, match=needle):
        li.import_csv(store, text_file(tmp_path, body), s)
    assert counts(store) == before


def test_binary_utf16_and_bad_bytes_are_refused(store, tmp_path):
    s = new_session(store)
    for blob in (b"Time,A\n\x00\x01\x02", GOOD.encode("utf-16"), b"\x89PNG\r\n\x1a\n" + bytes(range(1, 40))):
        with pytest.raises(li.ImportRejected):
            li.import_csv(store, text_file(tmp_path, blob, "b.bin"), s)
    assert counts(store) == (0, 0, 0, 0)


def test_ansi_file_is_read_with_a_warning(store, tmp_path):
    s = new_session(store)
    body = GOOD.replace("Channel A", "Kanal ä")  # not valid UTF-8 when written as cp1252
    r = li.import_csv(store, text_file(tmp_path, body, encoding="cp1252"), s)
    assert any("ANSI" in w for w in r["warnings"]) and r["channel"] == "Kanal ä"


def test_user_overrides_and_ambiguity(store, tmp_path):
    s = new_session(store)
    body = "Time,Channel A,Channel B\n0,12,1\n1,12.5,1\n"
    with pytest.raises(li.ImportRejected, match="--time-unit"):
        li.import_csv(store, text_file(tmp_path, body), s, channel="Channel A")
    with pytest.raises(li.ImportRejected, match="--voltage-unit"):
        li.import_csv(store, text_file(tmp_path, body), s, channel="Channel A", time_unit="s")
    r = li.import_csv(store, text_file(tmp_path, body), s, channel="channel a", time_unit="s", voltage_unit="v")
    assert r["rate_hz"] == 1 and r["unit_original"] == "V"
    assert store.one("SELECT MAX(value) v FROM logger_samples")["v"] == 12.5
    # a comma delimiter cannot carry decimal commas
    with pytest.raises(li.ImportRejected, match="columns"):
        li.import_csv(store, text_file(tmp_path, "Time,V\n(s),(V)\n0,12,5\n1,12,5\n", "c.csv"), s)


def test_failure_on_the_last_row_of_a_large_file_leaves_nothing(store, tmp_path):
    s = new_session(store)
    rows = "\n".join(f"{i},{12000 + i % 7}" for i in range(60_000))
    path = text_file(tmp_path, f"Time,A\n(ms),(mV)\n\n{rows}\n60000,nan\n")
    before = counts(store)
    with pytest.raises(li.ImportRejected, match="line 60004"):
        li.import_csv(store, path, s)
    assert counts(store) == before
    assert store.one("SELECT COUNT(*) n FROM logger_samples")["n"] == 0


def test_dry_run_validates_and_writes_nothing(store, tmp_path):
    s = new_session(store)
    r = li.import_csv(store, text_file(tmp_path, GOOD), s, dry_run=True)
    assert r["dry_run"] and r["samples"] == 3 and counts(store) == (0, 0, 0, 0)
    with pytest.raises(li.ImportRejected):
        li.import_csv(store, text_file(tmp_path, GOOD.replace("12010", "x"), "d.csv"), s, dry_run=True)


def test_size_and_row_caps(store, tmp_path):
    s = new_session(store)
    path = text_file(tmp_path, GOOD)
    with pytest.raises(li.ImportRejected, match="larger"):
        li.import_csv(store, path, s, max_bytes=20)
    with pytest.raises(li.ImportRejected, match="more than 2 rows"):
        li.import_csv(store, path, s, max_rows=2)
    assert counts(store) == (0, 0, 0, 0)
    assert li.MAX_ROWS == 2_000_000 and li.MAX_BYTES == 64 * 1024 * 1024
    assert li.import_csv(store, path, s, max_rows=3)["samples"] == 3


def test_duplicates_are_refused_everywhere_until_removed(store, tmp_path):
    a, b = new_session(store), new_session(store)
    first = text_file(tmp_path, GOOD, "one.csv")
    r = li.import_csv(store, first, a)
    for path, target in ((first, a), (text_file(tmp_path, GOOD, "renamed.csv"), a), (first, b)):
        with pytest.raises(li.DuplicateImport, match="IMP-000001"):
            li.import_csv(store, path, target)
    with pytest.raises(li.DuplicateImport):
        li.import_csv(store, first, a, dry_run=True)
    assert store.one("SELECT COUNT(*) n FROM imports")["n"] == 1
    li.remove_import(store, r["import_id"])
    assert counts(store)[:2] == (0, 0) and store.one("SELECT detail FROM audit WHERE kind='logger_remove'")
    assert li.import_csv(store, first, b)["samples"] == 3


def test_running_and_unknown_sessions_are_refused(store, tmp_path):
    running = new_session(store, status="running")
    path = text_file(tmp_path, GOOD)
    with pytest.raises(li.ImportRejected, match="still recording"):
        li.import_csv(store, path, running)
    with pytest.raises(KeyError, match="not found"):
        li.import_csv(store, path, "S-000099")
    with pytest.raises(KeyError):
        li.import_csv(store, path, "garbage")
    with pytest.raises(li.ImportRejected, match="no such file"):
        li.import_csv(store, tmp_path / "missing.csv", new_session(store))
    assert counts(store) == (0, 0, 0, 0)


def test_import_does_not_change_detections_or_summary(tmp_path):
    runs = []
    for with_logger in (False, True):
        store = Store(tmp_path / f"t{with_logger}.db")
        s = Runner(store).simulate("low_battery", seed=3)
        if with_logger:
            li.import_csv(store, write_csv(tmp_path / "t.csv"), s.n, offset_s=60)
        q = Queries(store)
        dets = [(d["rule_id"], d["count"], d["t_first"]) for d in q.detections(session=s.id)]
        rules = [r for r in Runner(store, recover=False).rules if r.id == "RD-ELEC-003"]
        runs.append((dets, summarize(store, s.n), evaluate_recording(store, s.n, rules)["firings"],
                     q.session(s.id)["summary"]))
    assert runs[0] == runs[1] and runs[0][0]
    assert "logger_voltage" not in runs[1][1]["signals"] and "logger_voltage" not in runs[1][1]["warm_idle"]


def test_logger_signal_is_never_a_live_reading_or_a_rule_input(store):
    new_session(store)
    q = Queries(store)
    assert "logger_voltage" not in q.latest("sim-ranger")["signals"]
    assert "logger_voltage" not in q.capabilities("sim-ranger")["signals"]
    from rangerdanger.detection.rules import parse_rule
    rule = {"id": "RD-X-001", "title": "x", "category": "electrical", "severity": "low"}
    with pytest.raises(ValueError, match="external logger"):
        parse_rule("id: RD-X-001\ncondition: {signal: logger_voltage, op: '<', value: 1}\n")
    assert rule


def test_deleting_cascades_to_imports_and_samples(store, tmp_path):
    for i, how in enumerate(("session", "retention", "vehicle")):
        old = "2020-01-01T00:00:00+00:00" if how == "retention" else "2026-01-01T00:00:00+00:00"
        s = new_session(store, started=old)
        keep = new_session(store)
        r = li.import_csv(store, write_csv(tmp_path / f"{how}.csv"), s)
        li.import_csv(store, write_csv(tmp_path / f"keep{how}.csv", "ms_V"), keep)
        assert counts(store)[1] == 8000
        if how == "session":
            store.delete_session(s)
        elif how == "retention":
            assert store.apply_retention()["sessions_deleted"] >= 1
        else:
            store.delete_all_data("sim-ranger")
        left = store.rows("SELECT n FROM imports")
        if how == "vehicle":
            assert left == [] and counts(store)[1] == 0
        else:
            assert [x["n"] for x in left] == [r["import_id"] + 1] and counts(store)[1] == 4000
            store.delete_session(keep)
        assert counts(store)[:2] == (0, 0), how


def test_backup_contains_the_tables(store, tmp_path):
    li.import_csv(store, text_file(tmp_path, GOOD), new_session(store))
    dest = tmp_path / "b.db"
    store.backup(dest)
    with sqlite3.connect(dest) as db:
        assert db.execute("SELECT COUNT(*) FROM imports").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM logger_samples").fetchone()[0] == 3


def test_old_databases_upgrade_silently(tmp_path):
    path = tmp_path / "old.db"
    Store(path).db.executescript("DROP TABLE imports; DROP TABLE logger_samples;")
    store = Store(path)  # schema uses CREATE TABLE IF NOT EXISTS
    assert store.one("SELECT COUNT(*) n FROM imports")["n"] == 0


def test_statistics_and_points_cap(store, tmp_path):
    s = new_session(store)
    rows = "\n".join(f"{i},{12000 + (i % 100)}" for i in range(30_000))
    r = li.import_csv(store, text_file(tmp_path, f"Time,A\n(ms),(mV)\n\n{rows}\n"), s)
    q = Queries(store)
    st = q.statistics(r["session_id"], "logger_voltage")
    assert st["samples"] == 30_000 and st["min"] == 12.0 and st["max"] == 12.099 and st["external"]
    out = q.telemetry(r["session_id"], ["logger_voltage"], points=10**9)["series"]["logger_voltage"]
    assert len(out["t"]) <= 20_000 and out["samples"] == 30_000
    assert min(out["v"]) == 12.0 and max(out["v"]) == pytest.approx(12.099)
    small = q.telemetry(r["session_id"], ["logger_voltage"], 10.0, 11.0, points=10)["series"]["logger_voltage"]
    assert len(small["t"]) <= 10 and all(10 <= t <= 11 for t in small["t"])


def test_large_import_downsamples_quickly_and_keeps_a_short_dip(store, tmp_path):
    n = 2_000_000
    s = new_session(store)
    path = tmp_path / "big.csv"
    with open(path, "w", newline="\n") as f:
        f.write("Time,A\n(ms),(mV)\n\n")
        f.write("".join(f"{i * 0.01:.2f},{9100 if i == 1_234_567 else 12600 + i % 5}\n" for i in range(n)))
    start = time.perf_counter()
    r = li.import_csv(store, path, s, offset_s=1.0)
    imported = time.perf_counter() - start
    assert r["samples"] == n and imported < 240  # generous: ~2M rows in one transaction
    q = Queries(store)
    start = time.perf_counter()
    series = q.telemetry(r["session_id"], ["logger_voltage"], points=20_000)["series"]["logger_voltage"]
    took = time.perf_counter() - start
    assert took < 10 and len(series["t"]) <= 20_000 and series["samples"] == n
    assert min(series["v"]) == pytest.approx(9.1)  # the one-sample dip survives
    assert series["t"][series["v"].index(min(series["v"]))] == pytest.approx(1234567 * 1e-5 + 1.0)
    window = q.telemetry(r["session_id"], ["logger_voltage"], 13.0, 14.0, points=100)["series"]["logger_voltage"]
    assert min(window["v"]) == pytest.approx(9.1) and len(window["t"]) <= 100


def test_api_imports_export_and_no_write_endpoint(tmp_path):
    store = Store(tmp_path / "t.db")
    s = Runner(store).simulate("healthy_idle", seed=2)
    li.import_csv(store, write_csv(tmp_path / "t.csv"), s.n, offset_s=3, device="synthetic")
    with TestClient(create_app(store), base_url="http://127.0.0.1:8420") as c:
        got = c.get(f"/api/sessions/{s.id}/imports").json()
        assert got[0]["id"] == "IMP-000001" and got[0]["synthetic"] is True and got[0]["samples"] == 4000
        assert {"offset_s", "aligned", "rate_hz", "warnings", "sha256", "device", "t_first", "t_last"} <= got[0].keys()
        assert c.get("/api/sessions/S-009999/imports").status_code == 404
        t = c.get(f"/api/sessions/{s.id}/telemetry", params={"signals": "logger_voltage,adapter_voltage",
                                                           "points": 10**9})
        assert t.status_code == 422  # the API itself caps points
        t = c.get(f"/api/sessions/{s.id}/telemetry", params={"signals": "logger_voltage", "points": 20000}).json()
        assert t["series"]["logger_voltage"]["external"] is True
        exported = c.get(f"/api/sessions/{s.id}/export.json").json()
        assert exported["logger_imports"][0]["samples"] == 4000
        assert all(x["signal"] != "logger_voltage" for x in exported["samples"])  # metadata only, not raw rows
        assert "logger_voltage" not in c.get(f"/api/sessions/{s.id}/export.csv").text
        assert any(x["name"] == "logger_voltage" and x["external"] for x in c.get("/api/signals").json())
        for method in ("post", "put", "delete", "patch"):
            assert getattr(c, method)(f"/api/sessions/{s.id}/imports").status_code in (404, 405)


def test_seed_history_attaches_one_labelled_synthetic_trace(tmp_path):
    store = Store(tmp_path / "t.db")
    Runner(store).seed_history()
    rows = store.rows("SELECT * FROM imports")
    assert len(rows) == 1 and rows[0]["synthetic"] == 1 and rows[0]["device"] == "synthetic demo trace"


def test_cli_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    Runner(Store(config.db_path())).simulate("healthy_idle")
    good, bad = write_csv(tmp_path / "g.csv"), text_file(tmp_path, GOOD.replace("12010", "nan"), "bad.csv")
    base = ["logger", "import", "--session", "S-000001"]
    assert cli.main([*base, str(good), "--dry-run"]) == 0
    assert cli.main([*base, str(good), "--offset", "1", "--device", "PicoScope"]) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC" in out and "aligned (set by you)" in out and "4000 samples" in out
    assert cli.main([*base, str(good)]) == 3
    assert cli.main([*base, str(bad)]) == 2
    assert cli.main(["logger", "import", "--session", "S-000042", str(good)]) == 2
    assert cli.main(["logger", "list"]) == 0 and "IMP-000001" in capsys.readouterr().out
    assert cli.main(["logger", "realign", "IMP-000001", "--offset", "2.5"]) == 0
    assert cli.main(["logger", "remove", "1"]) == 0
    assert cli.main(["logger", "remove", "1"]) == 2


def test_importer_cannot_reach_the_adapter():
    src = Path(li.__file__).read_text(encoding="utf-8")
    assert not re.search(r"^\s*(from|import)\s+.*(links|safety|serial)", src, re.MULTILINE)
    assert not re.search(r"GuardedTransport|SerialLink|serial", src)


# -- review fixes

@pytest.mark.parametrize("row", ["0,nan", "0,Infinity", "0,-inf", "0,1e999", "0,abc", "0,", "nan,12", "1e999,12",
                                 "abc,12", ",12", "0,1_2", "0,١٢", "1_0,12"])
@pytest.mark.parametrize("units", ["(s),(V)\n", ""])
def test_a_bad_first_data_row_is_refused_not_skipped(store, tmp_path, row, units):
    s = new_session(store)
    body = f"Time (s),A (V)\n{units}{row}\n1,12\n2,12\n3,12\n".replace("Time (s),A (V)", "Time,A") \
        if units else f"Time (s),A (V)\n{row}\n1,12\n2,12\n3,12\n"
    line = 3 if units else 2
    for dry in (False, True):
        with pytest.raises(li.ImportRejected, match=f"line {line}"):
            li.import_csv(store, text_file(tmp_path, body), s, dry_run=dry)
    assert counts(store) == (0, 0, 0, 0)


def test_trailing_blank_lines_are_fine_but_blank_lines_inside_are_not(store, tmp_path):
    s = new_session(store)
    r = li.import_csv(store, text_file(tmp_path, GOOD + "\n\n  \n"), s)
    assert r["samples"] == 3
    with pytest.raises(li.ImportRejected, match="line 4"):
        li.import_csv(store, text_file(tmp_path, "Time,A\n(s),(V)\n0,12\n\n1,12\n2,12\n", "i.csv"), s)


def test_the_hashed_bytes_are_the_parsed_bytes(store, tmp_path):
    s = new_session(store)
    path = text_file(tmp_path, GOOD)
    original = path.read_bytes()
    real_one, swapped = store.one, []

    def swap_after_the_file_was_read(sql, *args):
        if "sha256" in sql and not swapped:
            swapped.append(1)
            path.write_bytes(GOOD.replace("12000", "11000").encode())
        return real_one(sql, *args)
    store.one = swap_after_the_file_was_read
    r = li.import_csv(store, path, s)
    store.one = real_one
    assert swapped and r["sha256"] == __import__("hashlib").sha256(original).hexdigest()
    assert store.rows("SELECT value FROM logger_samples ORDER BY seq")[0]["value"] == 12.0  # not 11.0


def test_conversion_is_one_division_with_no_rounding(store, tmp_path):
    import random
    rnd = random.Random(5)
    ts = [f"{i + rnd.random():.12f}" for i in range(400)]  # ms, 12 decimals
    vs = [f"{9000 + rnd.random() * 6000:.5f}" for _ in range(400)]  # mV, 5 decimals
    body = "Time,A\n(ms),(mV)\n\n" + "\n".join(f"{t},{v}" for t, v in zip(ts, vs, strict=True)) + "\n"
    li.import_csv(store, text_file(tmp_path, body), new_session(store))
    got = store.rows("SELECT t_src, value FROM logger_samples ORDER BY seq")
    assert [x["t_src"] for x in got] == [float(t) / 1000 for t in ts]
    assert [x["value"] for x in got] == [float(v) / 1000 for v in vs]
    # seconds and volts are stored as they are written
    li.import_csv(store, text_file(tmp_path, "Time,A\n(s),(V)\n0.123456789012,12.3456789\n1.5,12\n", "s.csv"),
                  new_session(store))
    assert store.one("SELECT t_src, value FROM logger_samples WHERE import_id=2 AND seq=0") == {
        "t_src": 0.123456789012, "value": 12.3456789}


def test_original_unit_keeps_the_files_own_token(store, tmp_path):
    li.import_csv(store, text_file(tmp_path, "Time,A\n(ms),(mV)\n0,12000\n1,12000\n"), new_session(store))
    li.import_csv(store, text_file(tmp_path, "Time,A\n(s),(volts)\n0,12\n1,12\n", "v.csv"), new_session(store))
    assert [r["unit_original"] for r in store.rows("SELECT unit_original FROM imports ORDER BY n")] == ["mV", "volts"]
    assert store.one("SELECT scale_to_volts s FROM imports WHERE n=2")["s"] == 1


def test_cli_survives_a_device_name_the_console_cannot_print(tmp_path):
    import os
    import subprocess
    import sys
    store = Store(tmp_path / "rangerdanger.db")
    sid = new_session(store)
    del store
    env = os.environ | {"RANGERDANGER_DATA": str(tmp_path), "PYTHONIOENCODING": "cp1252:strict"}
    cmd = [sys.executable, "-m", "rangerdanger.cli", "logger", "import", str(write_csv(tmp_path / "t.csv")),
           "--session", f"S-{sid:06d}", "--offset", "1", "--device", "PicoScope ✓"]
    done = subprocess.run(cmd, env=env, capture_output=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    assert b"Traceback" not in done.stderr and b"PicoScope" in done.stdout
    again = subprocess.run(cmd, env=env, capture_output=True, timeout=60, check=False)
    assert again.returncode == 3


HOSTILE = "\x1b[31mred\x1b[0m" + chr(0x202E) + "evil" + chr(0x200B) + "\x07" + chr(0x2066) + "x" + chr(0x2069)


def test_untrusted_text_is_stripped_and_capped(store, tmp_path):
    s = new_session(store)
    body = f"Time,Chan{HOSTILE}\n(s),(V)\n0,12\n1,12\n"
    name = "a" + chr(0x202E) + "txt.csv"
    r = li.import_csv(store, text_file(tmp_path, body, name), s, device=HOSTILE + "d" * 500)
    bad = re.compile("[\x00-\x1f\x7f-\x9f" + chr(0x200B) + "-" + chr(0x200F) + chr(0x202A) + "-" + chr(0x202E) + chr(0x2066) + "-" + chr(0x2069) + "]")
    for field in (r["device"], r["channel"], r["file_name"]):
        assert not bad.search(field) and len(field) <= 100
    assert r["device"].startswith("[31mred[0mevilx") and len(r["device"]) == 100
    with TestClient(create_app(store), base_url="http://127.0.0.1:8420") as c:
        got = c.get(f"/api/sessions/{r['session_id']}/imports").json()[0]
        assert not any(bad.search(str(v)) for v in got.values() if isinstance(v, str))
    with pytest.raises(li.ImportRejected) as err:
        li.import_csv(store, text_file(tmp_path, "Time,A\n(s),(V)\n0,12\n1,12\n", "b.csv"), s, channel=HOSTILE)
    assert not bad.search(str(err.value))


def test_a_huge_header_is_refused_quickly(store, tmp_path):
    s = new_session(store)
    path = text_file(tmp_path, "Time," + "A" * (8 * 1024 * 1024) + "\n(s),(V)\n0,12\n1,12\n")
    start = time.perf_counter()
    with pytest.raises(li.ImportRejected, match="line 1: longer than"):
        li.import_csv(store, path, s)
    assert time.perf_counter() - start < 5 and counts(store) == (0, 0, 0, 0)


def test_statistics_are_exact_and_labelled(store, tmp_path):
    s = new_session(store)
    r = li.import_csv(store, text_file(tmp_path, "Time,A\n(s),(V)\n0,12.0\n1,12.5\n2,13.0\n3,13.5\n"), s)
    st = Queries(store).statistics(r["session_id"], "logger_voltage")
    assert (st["samples"], st["min"], st["max"], st["mean"], st["std"]) == (4, 12.0, 13.5, 12.75, 0.559)
    assert st["synthetic"] is True and st["aligned"] is False and st["imports"] == ["IMP-000001"]
    assert any("NOT ALIGNED" in w for w in st["warnings"]) and st["external"] is True
    real = new_session(store, synthetic=0)
    li.import_csv(store, text_file(tmp_path, "Time,A\n(s),(V)\n0,12\n1,12\n", "r.csv"), real, offset_s=0)
    st = Queries(store).statistics(f"S-{real:06d}", "logger_voltage")
    assert st["synthetic"] is False and st["aligned"] is True and st["warnings"] == []


def test_several_imports_share_the_points_budget_and_stay_sorted(store, tmp_path):
    s = new_session(store)
    for k in range(5):
        rows = "\n".join(f"{i * 0.001:.3f},{12 + k * 0.1 + (i % 7) * 0.01:.2f}" for i in range(200))
        li.import_csv(store, text_file(tmp_path, f"Time,A\n(s),(V)\n{rows}\n", f"f{k}.csv"), s, offset_s=k * 0.01)
    series = Queries(store).telemetry(f"S-{s:06d}", ["logger_voltage"], points=10)["series"]["logger_voltage"]
    assert len(series["t"]) <= 10 and series["t"] == sorted(series["t"]) and len(series["imports"]) == 5
    assert series["samples"] == 1000


def test_a_short_dip_survives_one_import_with_few_points(store, tmp_path):
    s = new_session(store)
    rows = "\n".join(f"{i},{9000 if i == 3333 else 12000}" for i in range(5000))
    li.import_csv(store, text_file(tmp_path, f"Time,A\n(ms),(mV)\n{rows}\n"), s)
    out = Queries(store).telemetry(f"S-{s:06d}", ["logger_voltage"], points=10)["series"]["logger_voltage"]
    assert len(out["t"]) <= 10 and min(out["v"]) == 9.0 and out["t"][out["v"].index(9.0)] == 3.333


def test_seeding_twice_skips_the_demo_trace(store):
    runner = Runner(store, recover=False)
    runner._seed_logger_trace(new_session(store))
    runner._seed_logger_trace(new_session(store))
    assert store.one("SELECT COUNT(*) n FROM imports")["n"] == 1


def test_bad_ids_are_clean_not_found_errors(store):
    from rangerdanger.store import parse_id
    for table, bad in (("imports", "IMP-²"), ("sessions", "S-٣"), ("sessions", "-5"), ("imports", "-1"),
                       ("sessions", "S-1_0")):
        with pytest.raises(KeyError):
            parse_id(table, bad)
    assert parse_id("sessions", "S-000005") == 5 and parse_id("imports", "7") == 7
    with TestClient(create_app(store), base_url="http://127.0.0.1:8420") as c:
        for bad in ("S-%C2%B2", "-5", "S-%D9%A3"):
            assert c.get(f"/api/sessions/{bad}/imports").status_code == 404


def test_import_event_is_placed_at_the_first_sample_in_session_time(store, tmp_path):
    li.import_csv(store, write_csv(tmp_path / "t.csv"), new_session(store), offset_s=5.0)
    assert store.one("SELECT t FROM events WHERE kind='logger_import'")["t"] == pytest.approx(4.5, abs=0.005)


def test_a_failure_after_rows_were_flushed_rolls_everything_back(store, tmp_path, monkeypatch):
    s = new_session(store)
    monkeypatch.setattr(li, "CHUNK", 10)
    calls = []
    real = li.now_iso

    def fail_when_the_audit_row_is_written():
        calls.append(1)
        if len(calls) > 1:  # 1st call: imported_at. 2nd: the audit row, after the event row and all samples
            raise RuntimeError("injected")
        return real()
    monkeypatch.setattr(li, "now_iso", fail_when_the_audit_row_is_written)
    rows = "\n".join(f"{i},12000" for i in range(55))
    with pytest.raises(RuntimeError, match="injected"):
        li.import_csv(store, text_file(tmp_path, f"Time,A\n(ms),(mV)\n{rows}\n"), s)
    assert counts(store) == (0, 0, 0, 0) and not store.db.in_transaction
    monkeypatch.setattr(li, "now_iso", real)
    assert li.import_csv(store, tmp_path / "x.csv", s)["samples"] == 55  # the same file imports fine afterwards
