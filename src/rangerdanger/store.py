"""SQLite persistence. One file, WAL mode, one shared connection behind a lock."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .config import DEFAULT_SETTINGS

SCHEMA = """
CREATE TABLE IF NOT EXISTS vehicles(id TEXT PRIMARY KEY, name TEXT, profile TEXT, synthetic INTEGER,
  engine TEXT, vin_masked TEXT, odometer_km REAL, created_at TEXT);
CREATE TABLE IF NOT EXISTS sessions(n INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id TEXT, started_at TEXT,
  ended_at TEXT, status TEXT, source TEXT, synthetic INTEGER, scenario TEXT, seed INTEGER, adapter TEXT,
  capabilities TEXT DEFAULT '{}', summary TEXT DEFAULT '{}', note TEXT DEFAULT '', label TEXT DEFAULT 'normal');
CREATE TABLE IF NOT EXISTS samples(session INTEGER, t REAL, signal TEXT, value REAL);
CREATE INDEX IF NOT EXISTS samples_idx ON samples(session, signal, t);
CREATE TABLE IF NOT EXISTS frames(session INTEGER, t REAL, request TEXT, response TEXT, latency_ms REAL);
CREATE INDEX IF NOT EXISTS frames_idx ON frames(session, t);
CREATE TABLE IF NOT EXISTS events(n INTEGER PRIMARY KEY AUTOINCREMENT, session INTEGER, t REAL, kind TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS events_idx ON events(session, kind, t);
CREATE TABLE IF NOT EXISTS detections(n INTEGER PRIMARY KEY AUTOINCREMENT, session INTEGER, vehicle_id TEXT,
  rule_id TEXT, title TEXT, category TEXT, severity TEXT, confidence REAL, t_first REAL, t_last REAL,
  count INTEGER, status TEXT, created_at TEXT, investigation INTEGER);
CREATE TABLE IF NOT EXISTS evidence(n INTEGER PRIMARY KEY AUTOINCREMENT, session INTEGER, detection INTEGER,
  investigation INTEGER, kind TEXT, stance TEXT, signal TEXT, t0 REAL, t1 REAL, value REAL, statement TEXT);
CREATE TABLE IF NOT EXISTS investigations(n INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id TEXT, category TEXT,
  title TEXT, rule_id TEXT, severity TEXT, confidence REAL, status TEXT, created_at TEXT, updated_at TEXT,
  doc TEXT DEFAULT '{}', resolution TEXT);
CREATE TABLE IF NOT EXISTS maintenance(n INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id TEXT, date TEXT,
  kind TEXT, title TEXT, odometer_km REAL, cost REAL, receipt_ref TEXT, notes TEXT, investigation INTEGER);
CREATE TABLE IF NOT EXISTS fillups(n INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id TEXT, date TEXT, odometer_km REAL,
  volume_l REAL, total_cost REAL, full_tank INTEGER, missed_before INTEGER DEFAULT 0, fuel_grade TEXT, note TEXT,
  synthetic INTEGER, created_at TEXT);
CREATE INDEX IF NOT EXISTS fillups_idx ON fillups(vehicle_id, date, odometer_km);
CREATE TABLE IF NOT EXISTS reminders(n INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id TEXT, title TEXT,
  interval_km REAL, interval_days INTEGER, last_km REAL, last_date TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS audit(n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, kind TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS imports(n INTEGER PRIMARY KEY AUTOINCREMENT, session INTEGER, kind TEXT, signal TEXT,
  file_name TEXT, sha256 TEXT, imported_at TEXT, format TEXT, device TEXT, channel TEXT, unit_original TEXT,
  scale_to_volts REAL, samples INTEGER, t_src_first REAL, t_src_last REAL, interval_s REAL, rate_hz REAL,
  max_interval_dev REAL, offset_s REAL, aligned INTEGER, synthetic INTEGER, note TEXT DEFAULT '');
CREATE UNIQUE INDEX IF NOT EXISTS imports_sha ON imports(sha256);
CREATE INDEX IF NOT EXISTS imports_session ON imports(session);
CREATE TABLE IF NOT EXISTS logger_samples(import_id INTEGER, seq INTEGER, t_src REAL, value REAL);
CREATE INDEX IF NOT EXISTS logger_seq ON logger_samples(import_id, seq);
CREATE INDEX IF NOT EXISTS logger_t ON logger_samples(import_id, t_src);
"""
PREFIX = {"sessions": "S", "detections": "DET", "evidence": "EV", "investigations": "INV",
          "maintenance": "MNT", "fillups": "FIL", "reminders": "REM", "imports": "IMP"}
JSON_COLS = {"capabilities", "summary", "data", "doc", "resolution"}

SIM_VEHICLE = "sim-ranger"
REAL_VEHICLE = "ranger-2004"


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def public_id(table: str, n: int) -> str:
    return f"{PREFIX[table]}-{n:06d}"


def parse_id(table: str, value: str | int) -> int:
    if isinstance(value, int):
        return value
    prefix, dash, num = value.rpartition("-")
    if prefix not in ("", PREFIX[table]) or (dash and not prefix) or not (num.isascii() and num.isdigit()) \
            or len(num) > 12:
        raise KeyError(f"{value!r} is not a {table} id")
    return int(num)


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, timeout=15)
        self.db.row_factory = sqlite3.Row
        with self.lock:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=NORMAL")
            self.db.execute("PRAGMA secure_delete=ON")  # overwrite deleted rows instead of leaving them readable
            self.db.executescript(SCHEMA)
            for vid, name, syn in ((REAL_VEHICLE, "2004 Ford Ranger Edge 4x4", 0),
                                   (SIM_VEHICLE, "Simulated Ranger", 1)):
                self.db.execute("INSERT OR IGNORE INTO vehicles(id,name,profile,synthetic,engine,created_at) "
                                "VALUES(?,?,?,?,?,?)",
                                (vid, name, "ford/ranger-2004", syn, "simulated" if syn else "unconfirmed", now_iso()))
            self.db.commit()

    # -- generic helpers. Table and column names only ever come from code, values are always bound.
    def rows(self, sql: str, *args: Any) -> list[dict]:
        with self.lock:
            return [self._row(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, *args: Any) -> dict | None:
        found = self.rows(sql, *args)
        return found[0] if found else None

    @staticmethod
    def _row(r: sqlite3.Row) -> dict:
        d = dict(r)
        for k in JSON_COLS & d.keys():
            d[k] = json.loads(d[k]) if d[k] else None
        return d

    def run(self, sql: str, *args: Any) -> sqlite3.Cursor:
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur

    def insert(self, table: str, **cols: Any) -> int:
        vals = [json.dumps(v) if k in JSON_COLS and v is not None else v for k, v in cols.items()]
        sql = f"INSERT INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})"
        return int(self.run(sql, *vals).lastrowid)

    def update(self, table: str, n: int | str, key: str = "n", **cols: Any) -> None:
        vals = [json.dumps(v) if k in JSON_COLS and v is not None else v for k, v in cols.items()]
        sql = f"UPDATE {table} SET {','.join(f'{c}=?' for c in cols)} WHERE {key}=?"
        self.run(sql, *vals, n)

    @contextmanager
    def transaction(self):
        """All-or-nothing writes on the shared connection. Do not call run/insert/audit inside: they commit."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
            except BaseException:
                self.db.rollback()
                raise
            self.db.commit()

    def write_batch(self, session: int, samples: list, frames: list) -> None:
        with self.lock:
            self.db.executemany("INSERT INTO samples VALUES(?,?,?,?)", [(session, *s) for s in samples])
            self.db.executemany("INSERT INTO frames VALUES(?,?,?,?,?)", [(session, *f) for f in frames])
            self.db.commit()

    def event(self, session: int, t: float, kind: str, data: dict) -> int:
        return self.insert("events", session=session, t=round(t, 2), kind=kind, data=data)

    def audit(self, kind: str, detail: str) -> None:
        self.insert("audit", at=now_iso(), kind=kind, detail=detail[:500])

    # -- settings
    def settings(self) -> dict:
        saved = {r["key"]: json.loads(r["value"]) for r in self.rows("SELECT key, value FROM settings")}
        return DEFAULT_SETTINGS | {k: v for k, v in saved.items() if k in DEFAULT_SETTINGS}

    def save_settings(self, changes: dict) -> dict:
        unknown = changes.keys() - DEFAULT_SETTINGS.keys()
        if unknown:
            raise ValueError(f"unknown settings: {', '.join(sorted(unknown))}")
        for k, v in changes.items():
            self.run("INSERT OR REPLACE INTO settings VALUES(?,?)", k, json.dumps(v))
        self.audit("settings_changed", ", ".join(sorted(changes)))
        return self.settings()

    # -- lifecycle
    def delete_session(self, n: int) -> None:
        """Delete a session and everything measured in it. Investigations keep their own text."""
        with self.lock:
            self.db.execute("DELETE FROM logger_samples WHERE import_id IN (SELECT n FROM imports WHERE session=?)", (n,))
            for table, col in (("imports", "session"), ("samples", "session"), ("frames", "session"),
                               ("events", "session"), ("evidence", "session"), ("detections", "session"),
                               ("sessions", "n")):
                self.db.execute(f"DELETE FROM {table} WHERE {col}=?", (n,))
            # drop investigations that no longer have any detection behind them
            self.db.execute("DELETE FROM investigations WHERE resolution IS NULL AND n NOT IN "
                            "(SELECT investigation FROM detections WHERE investigation IS NOT NULL)")
            self.db.commit()
        self.audit("session_deleted", public_id("sessions", n))

    def apply_retention(self) -> dict:
        cfg = self.settings()
        cut = (datetime.now(UTC) - timedelta(days=cfg["retention_days"])).isoformat()
        raw_cut = (datetime.now(UTC) - timedelta(days=cfg["raw_frame_retention_days"])).isoformat()
        old = [r["n"] for r in self.rows("SELECT n FROM sessions WHERE started_at<? AND status!='running'", cut)]
        for n in old:
            self.delete_session(n)
        frames = self.run("DELETE FROM frames WHERE session IN (SELECT n FROM sessions WHERE started_at<?)",
                          raw_cut).rowcount
        return {"sessions_deleted": len(old), "raw_frames_deleted": frames}

    def delete_all_data(self, vehicle_id: str) -> int:
        ids = [r["n"] for r in self.rows("SELECT n FROM sessions WHERE vehicle_id=?", vehicle_id)]
        for n in ids:
            self.delete_session(n)
        for table in ("investigations", "maintenance", "fillups", "reminders"):
            self.run(f"DELETE FROM {table} WHERE vehicle_id=?", vehicle_id)
        self.run("UPDATE vehicles SET vin_masked=NULL, odometer_km=NULL WHERE id=?", vehicle_id)
        self.audit("vehicle_data_deleted", vehicle_id)
        with self.lock:
            self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return len(ids)

    def backup(self, dest: Path) -> None:
        with self.lock, sqlite3.connect(dest) as out:
            self.db.backup(out)
        out.close()
