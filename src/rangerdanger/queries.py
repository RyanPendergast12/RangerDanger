"""Read-only queries shared by the API, the MCP server, reports and the AI assistant."""
from __future__ import annotations

import itertools
import re
import statistics
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache

import yaml

from . import config, fuel, vehicle_record
from .detection.rules import load_rules
from .investigation.investigator import load_playbooks
from .protocol.signals import SIGNALS
from .simulator.scenarios import SCENARIOS
from .store import Store, parse_id, public_id

MAX_POINTS = 20000  # most points one telemetry request may return
_REFS = {"session": "sessions", "investigation": "investigations", "detection": "detections"}


def present(table: str, row: dict) -> dict:
    """Swap integer keys for public ids."""
    out = dict(row)
    if "n" in out:
        out = {"id": public_id(table, out.pop("n"))} | out
    for col, ref in _REFS.items():
        if isinstance(out.get(col), int):
            out[col] = public_id(ref, out[col])
    if "synthetic" in out:
        out["synthetic"] = bool(out["synthetic"])
    return out


# A session that ended for one of these reasons did not end normally: its last values say nothing about the truck now.
FAILED_ENDS = frozenset({"adapter_unsafe", "port_busy", "vehicle_stopped_answering", "never_connected", "error",
                         "interrupted"})
STALE_AFTER_S = 30
_OK_ENDS = frozenset({"completed", "stopped", "engine_off_battery_saver"})  # same list as wizard.OK_ENDS
_TOPICS = {"electrical": "electrical", "fuel": "fuel_expenditure"}
_VERIFY_KIND = re.compile(r"^(RECORDS|OBD|MANUAL|WOULD ARGUE AGAINST)\b")
_BATTERY_WORDS = re.compile(r"batter|alternator|starter|terminal|cable|ground|charging", re.IGNORECASE)
_E = ["sessions", "adapter_voltage_state", "logger_imports", "maintenance_battery_records", "owner_reported"]
_USES = {"electrical": {"poor_connection": _E, "terminal_corrosion": ["maintenance_battery_records", "sessions"],
                        "weak_battery": ["sessions", "maintenance_battery_records", "owner_reported"],
                        "degraded_battery": ["sessions", "maintenance_battery_records", "owner_reported"],
                        "charging_fault": ["sessions", "logger_imports"], "starter_circuit": ["logger_imports", "sessions"],
                        "adapter_contact": ["adapter_quirks", "adapter_voltage_state"]},
         "fuel": {"distance_or_price": ["fuel"], "idling_short_trips": ["fuel", "recent_sessions"],
                  "thermostat_stuck_open": ["recent_sessions", "codes"], "maf_o2_fault": ["recent_sessions", "codes"],
                  "misfire": ["codes"], "fuel_delivery_or_leak": ["fuel", "codes"], "converter_clutch": ["codes"]}}


class Queries:
    def __init__(self, store: Store, now: Callable[[], datetime] | None = None) -> None:
        self.s = store
        self.now = now or (lambda: datetime.now(UTC))  # tests replace this to move time without waiting

    def _get(self, table: str, ident: str) -> dict:
        row = self.s.one(f"SELECT * FROM {table} WHERE n=?", parse_id(table, ident))
        if row is None:
            raise KeyError(f"{ident} not found")
        return present(table, row)

    # -- vehicles
    def vehicles(self) -> list[dict]:
        out = []
        for v in self.s.rows("SELECT * FROM vehicles ORDER BY synthetic"):
            v["synthetic"] = bool(v["synthetic"])
            v["sessions"] = self.s.one("SELECT COUNT(*) n FROM sessions WHERE vehicle_id=?", v["id"])["n"]
            out.append(v)
        return out

    def vehicle(self, vehicle_id: str) -> dict:
        v = next((v for v in self.vehicles() if v["id"] == vehicle_id), None)
        if v is None:
            raise KeyError(f"no vehicle {vehicle_id}")
        path = config.PROFILE_DIR / f"{v['profile']}.yaml"
        v["profile_data"] = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
        return v

    def capabilities(self, vehicle_id: str) -> dict:
        """Capabilities from the most recent connection. Before one exists, everything is unknown."""
        r = self.s.one("SELECT n, started_at, capabilities FROM sessions WHERE vehicle_id=? AND capabilities!='{}' "
                       "ORDER BY started_at DESC LIMIT 1", vehicle_id)
        if not r:
            return {"discovered": False, "note": "No connection yet. Every capability is unknown.",
                    "signals": {s: "unknown" for s in SIGNALS if not SIGNALS[s].external},
                    "services": {}, "modules": [], "pids": []}
        return {"discovered": True, "session": public_id("sessions", r["n"]), "at": r["started_at"]} | r["capabilities"]

    # -- sessions and telemetry
    def sessions(self, vehicle_id: str | None = None, limit: int = 50) -> list[dict]:
        rows = self.s.rows("SELECT * FROM sessions WHERE vehicle_id=COALESCE(?,vehicle_id) ORDER BY started_at DESC "
                           "LIMIT ?", vehicle_id, max(1, min(limit, 500)))
        out = []
        for r in rows:
            caps, summary = r.pop("capabilities"), r.pop("summary") or {}
            r["adapter"] = (caps or {}).get("adapter", {}).get("identity")
            r |= {k: summary.get(k) for k in ("duration_s", "distance_km", "detections", "codes", "end_reason",
                                              "start_min_voltage", "comm_errors", "reconnects")}
            out.append(present("sessions", r))
        return out

    def session(self, ident: str) -> dict:
        out = self._get("sessions", ident)
        n = parse_id("sessions", ident)
        out["events"] = self.s.rows("SELECT t, kind, data FROM events WHERE session=? AND kind!='comm_error' "
                                    "ORDER BY t LIMIT 500", n)
        out["findings"] = self.detections(session=ident)
        return out

    def _n(self, session: str) -> int:
        n = parse_id("sessions", session)
        if not self.s.one("SELECT n FROM sessions WHERE n=?", n):
            raise KeyError(f"{session} not found")
        return n

    def telemetry(self, session: str, signals: list[str], t0: float = -1e9, t1: float = 1e9, points: int = 800) -> dict:
        """Min/max-preserving downsample, so short dips stay visible in long recordings."""
        n = self._n(session)
        points = max(10, min(points, MAX_POINTS))
        out = {}
        for sig in signals:
            if sig not in SIGNALS:
                raise KeyError(f"unknown signal {sig!r}")
            if SIGNALS[sig].external:
                out[sig] = self._logger_series(n, sig, t0, t1, points)
                continue
            rows = self.s.rows("SELECT t, value FROM samples WHERE session=? AND signal=? AND t BETWEEN ? AND ? "
                               "ORDER BY t", n, sig, t0, t1)
            pts = _minmax([(r["t"], r["value"]) for r in rows], points)
            out[sig] = {"t": [p[0] for p in pts], "v": [p[1] for p in pts], "unit": SIGNALS[sig].unit,
                        "source": SIGNALS[sig].source, "samples": len(rows)}
        return {"session": session, "series": out}

    def _logger_series(self, n: int, sig: str, t0: float, t1: float, points: int) -> dict:
        """Imported logger samples in session time. Reduced in SQL: the raw rows never reach Python."""
        got_all, total, ids = [], 0, []
        imps = self.s.rows("SELECT n, offset_s, aligned, synthetic FROM imports WHERE session=? AND signal=? ORDER BY n",
                           n, sig)
        points_each = max(2, points // max(1, len(imps)))  # the budget is shared, then trimmed below
        for imp in imps:
            off, i = imp["offset_s"], imp["n"]
            lo = self.s.one("SELECT seq FROM logger_samples WHERE import_id=? AND t_src>=? ORDER BY t_src LIMIT 1",
                            i, t0 - off)
            hi = self.s.one("SELECT seq FROM logger_samples WHERE import_id=? AND t_src<=? ORDER BY t_src DESC LIMIT 1",
                            i, t1 - off)
            ids.append(public_id("imports", i))
            if lo is None or hi is None or hi["seq"] < lo["seq"]:
                continue
            a, b = lo["seq"], hi["seq"]
            count = b - a + 1
            total += count
            if count <= points_each:
                rows = self.s.rows("SELECT t_src, value FROM logger_samples WHERE import_id=? AND seq BETWEEN ? AND ? "
                                   "ORDER BY seq", i, a, b)
                got = {(r["t_src"], r["value"]) for r in rows}
            else:
                size = -(-count // max(1, points_each // 2))
                got = set()
                for agg in ("MIN", "MAX"):  # SQLite returns the row that holds the MIN or MAX in the bare column
                    got |= {(r["t_src"], r["v"]) for r in self.s.rows(
                        f"SELECT t_src, {agg}(value) v FROM logger_samples WHERE import_id=? AND seq BETWEEN ? AND ? "
                        "GROUP BY (seq-?)/?", i, a, b, a, size)}
            got_all += [(t + off, v) for t, v in got]
        pts = _minmax(sorted(got_all), points)
        return {"t": [p[0] for p in pts], "v": [p[1] for p in pts], "unit": SIGNALS[sig].unit, "source": SIGNALS[sig].source, "samples": total,
                "external": True, "imports": ids, "aligned": bool(imps) and all(x["aligned"] for x in imps),
                "synthetic": any(x["synthetic"] for x in imps)}

    def imports(self, session: str) -> list[dict]:
        """Provenance of every external logger recording attached to a session. Samples are not included."""
        n = self._n(session)
        s = self.s.one("SELECT summary FROM sessions WHERE n=?", n)
        last = self.s.one("SELECT MAX(t) t FROM samples WHERE session=?", n)["t"] or 0
        dur = ((s["summary"] or {}).get("duration_s")) or last
        out = []
        for r in self.s.rows("SELECT * FROM imports WHERE session=? ORDER BY n", n):
            r["aligned"] = bool(r["aligned"])
            r = present("imports", r)
            r["t_first"], r["t_last"] = r["t_src_first"] + r["offset_s"], r["t_src_last"] + r["offset_s"]
            warn = []
            if not r["aligned"]:
                warn.append("NOT ALIGNED: the offset was never set, so logger time 0 is shown at session time 0")
            if r["max_interval_dev"] > 0.01:
                warn.append(f"sample interval is irregular (up to {r['max_interval_dev']:.0%} from the median)")
            if r["t_last"] < 0 or r["t_first"] > dur:
                warn.append("the logger recording does not overlap this session's time range")
            out.append(r | {"warnings": warn})
        return out

    def latest(self, vehicle_id: str) -> dict:
        """Newest value of every signal with freshness, validity and support status.

        Age is measured against the session's own elapsed time, not against its last sample: if the adapter dies and
        every signal stops together, the last sample would otherwise make the data look fresh. A session that ended
        badly marks every signal that has a value as stale. "no_data" and "unsupported" stay apart (see `support`).
        """
        s = self.s.one("SELECT n, synthetic, status, started_at, summary, capabilities FROM sessions WHERE vehicle_id=? "
                       "ORDER BY started_at DESC, n DESC LIMIT 1", vehicle_id)
        if not s:
            return {"session": None, "running": False, "synthetic": False, "signals": {}, "end_reason": None}
        end = self.s.one("SELECT MAX(t) t FROM samples WHERE session=?", s["n"])["t"] or 0
        running = s["status"] == "running"
        reason = None if running else (s["summary"] or {}).get("end_reason")
        if running and not s["synthetic"]:  # simulated time is not wall time, so only real sessions use the wall clock
            try:
                elapsed = (self.now() - datetime.fromisoformat(s["started_at"])).total_seconds()
            except ValueError:
                elapsed = 0
            end = max(end, elapsed)
        failed = reason in FAILED_ENDS
        rows = {r["signal"]: r for r in self.s.rows(
            "SELECT signal, MAX(t) t, value FROM samples WHERE session=? GROUP BY signal", s["n"])}
        support = (s["capabilities"] or {}).get("signals", {})
        out = {}
        for name, sig in SIGNALS.items():
            if sig.external:  # imported logger data is never a live vehicle reading; see imports()
                continue
            r = rows.get(name)
            age = round(end - r["t"], 1) if r else None
            stale = r is not None and (failed or age > STALE_AFTER_S)
            out[name] = {"value": r["value"] if r else None, "unit": sig.unit, "label": sig.label,
                         "source": sig.source, "t": r["t"] if r else None, "age_s": age,
                         "support": support.get(name, "unknown"),
                         "validity": "no_data" if r is None else "stale" if stale else "valid"}
            if failed and r is not None:
                out[name]["end_reason"] = reason
        return {"session": public_id("sessions", s["n"]), "running": running,
                "synthetic": bool(s["synthetic"]), "signals": out, "end_reason": reason}

    # -- vehicle record and the owner's local file
    def vehicle_record(self, vehicle_id: str) -> dict:
        v = self.vehicle(vehicle_id)
        overlay = None if v["synthetic"] else vehicle_record.load_overlay(profile=str(v["profile"]))
        return vehicle_record.build_record(v, self.capabilities(vehicle_id), overlay)

    def owner_context(self, vehicle_id: str) -> dict | None:
        """Owner-reported battery facts, labelled. Never for the simulated vehicle."""
        if self.vehicle(vehicle_id)["synthetic"]:
            return None
        return vehicle_record.owner_battery(vehicle_record.load_overlay())

    def statistics(self, session: str, signal: str) -> dict:
        n = self._n(session)
        if signal not in SIGNALS:
            raise KeyError(f"unknown signal {signal!r}")
        sig = SIGNALS[signal]
        if sig.external:  # millions of rows: aggregates in SQL, no percentiles
            r = self.s.one("SELECT COUNT(*) n, MIN(l.value) lo, MAX(l.value) hi, AVG(l.value) m, AVG(l.value*l.value) m2 "
                           "FROM logger_samples l JOIN imports i ON i.n=l.import_id WHERE i.session=? AND i.signal=?",
                           n, signal)
            if not r["n"]:
                return {"session": session, "signal": signal, "samples": 0}
            imps = self.s.rows("SELECT n, aligned, synthetic FROM imports WHERE session=? AND signal=? ORDER BY n",
                               n, signal)
            warn = []
            if any(not i["aligned"] for i in imps):
                warn.append("NOT ALIGNED: at least one import has no offset set; statistics do not depend on it")
            if len({i["synthetic"] for i in imps}) > 1:
                warn.append("imports differ in their synthetic flag")
            return {"session": session, "signal": signal, "unit": sig.unit, "samples": r["n"], "min": r["lo"],
                    "max": r["hi"], "mean": round(r["m"], 3), "std": round(max(r["m2"] - r["m"] ** 2, 0) ** .5, 3),
                    "external": True, "source": sig.source, "imports": [public_id("imports", i["n"]) for i in imps],
                    "synthetic": any(i["synthetic"] for i in imps), "aligned": all(i["aligned"] for i in imps),
                    "warnings": warn}
        v = [r["value"] for r in self.s.rows("SELECT value FROM samples WHERE session=? AND signal=? ORDER BY t",
                                             n, signal)]
        if not v:
            return {"session": session, "signal": signal, "samples": 0}
        q = statistics.quantiles(v, n=20) if len(v) > 1 else [v[0]] * 19
        return {"session": session, "signal": signal, "unit": sig.unit, "samples": len(v), "min": min(v),
                "max": max(v), "mean": round(statistics.fmean(v), 3), "std": round(statistics.pstdev(v), 3),
                "p05": round(q[0], 3), "median": round(statistics.median(v), 3), "p95": round(q[-1], 3)}

    def compare(self, a: str, b: str) -> dict:
        xa, xb = self._get("sessions", a)["summary"] or {}, self._get("sessions", b)["summary"] or {}
        ia, ib = xa.get("warm_idle", {}), xb.get("warm_idle", {})
        out = {"a": a, "b": b, "warm_idle": {
            k: {"label": SIGNALS[k].label, "a": ia[k], "b": ib[k], "unit": SIGNALS[k].unit,
                "change": round(ib[k] - ia[k], 3)} for k in sorted(ia.keys() & ib.keys())}}
        for key in ("codes", "rules"):
            sa, sb = set(xa.get(key, [])), set(xb.get(key, []))
            out |= {f"{key}_only_a": sorted(sa - sb), f"{key}_only_b": sorted(sb - sa)}
        out["start_min_voltage"] = {"a": xa.get("start_min_voltage"), "b": xb.get("start_min_voltage")}
        info = {k: self._session_label(i) for k, i in (("a", a), ("b", b))}
        warn = []
        if info["a"]["synthetic"] != info["b"]["synthetic"]:
            warn.append("One session is SYNTHETIC (simulator) and the other is not: this says nothing about a real truck.")
        elif info["a"]["synthetic"]:
            warn.append("Both sessions are SYNTHETIC (simulator data).")
        for k, x in info.items():
            if x["end_reason"] in FAILED_ENDS:
                warn.append(f"Session {k} ended abnormally ({x['end_reason']}): its values may be stale or partial.")
            if x["logger_imports"]:
                warn.append(f"Session {k} has external logger recordings. They are a separate source and are not part "
                            "of these numbers" + ("; at least one is NOT ALIGNED."
                                                  if any(not i["aligned"] for i in x["logger_imports"]) else "."))
        return out | {"sessions": info, "warnings": warn}

    def _session_label(self, ident: str) -> dict:
        s = self._get("sessions", ident)
        return {"id": ident, "synthetic": s["synthetic"], "started_at": s["started_at"],
                "end_reason": (s["summary"] or {}).get("end_reason"), "logger_imports": self._import_labels(ident)}

    def _import_labels(self, session: str) -> list[dict]:
        """External logger recordings of one session, labelled. No samples and no file hash."""
        return [{"id": i["id"], "session": session, "file_name": i["file_name"], "device": i["device"],
                 "channel": i["channel"], "signal": i["signal"], "samples": i["samples"], "aligned": i["aligned"],
                 "synthetic": i["synthetic"], "offset_s": i["offset_s"], "imported_at": i["imported_at"],
                 "warnings": i["warnings"],
                 "label": ("EXTERNAL LOGGER, " + ("SYNTHETIC" if i["synthetic"] else "real") + ", "
                           + ("aligned" if i["aligned"] else "NOT ALIGNED") + ": a separate source, never used by rules")}
                for i in self.imports(session)]

    def compare_to_baseline(self, session: str) -> dict:
        """One session against the mean of this vehicle's healthy finished sessions (same real or synthetic kind)."""
        s = self._get("sessions", session)
        sm = s["summary"] or {}
        rows = [r for r in self.s.rows("SELECT n, summary FROM sessions WHERE vehicle_id=? AND status='finished' "
                                       "AND synthetic=? AND n!=?", s["vehicle_id"], int(s["synthetic"]),
                                       parse_id("sessions", session))
                if not (r["summary"] or {}).get("detections") and (r["summary"] or {}).get("end_reason") in _OK_ENDS]
        base = [r["summary"] for r in rows]
        out = {"session": session, "vehicle_id": s["vehicle_id"], "synthetic": s["synthetic"],
               "end_reason": sm.get("end_reason"), "logger_imports": self._import_labels(session),
               "baseline_sessions": len(base), "enough_data": len(base) >= 2, "warm_idle": {}, "warnings": []}
        if s["synthetic"]:
            out["warnings"].append("SYNTHETIC: this compares simulator data with simulator data.")
        if sm.get("end_reason") in FAILED_ENDS:
            out["warnings"].append(f"The session ended abnormally ({sm['end_reason']}): its values may be stale or partial.")
        if len(base) < 2:
            out["note"] = "Fewer than 2 healthy sessions to compare with. No baseline can be made, which is not the same as normal."
            return out
        mine = sm.get("warm_idle") or {}
        for k in sorted(mine):
            vals = [b["warm_idle"][k] for b in base if k in (b.get("warm_idle") or {})]
            if k in SIGNALS and len(vals) >= 2:
                m = statistics.fmean(vals)
                out["warm_idle"][k] = {"label": SIGNALS[k].label, "unit": SIGNALS[k].unit, "session": mine[k],
                                       "baseline_mean": round(m, 3), "baseline_n": len(vals),
                                       "change": round(mine[k] - m, 3)}
        volts = [b["start_min_voltage"] for b in base if b.get("start_min_voltage")]
        out["start_min_voltage"] = {"session": sm.get("start_min_voltage"),
                                    "baseline_mean": round(statistics.fmean(volts), 2) if volts else None}
        out["note"] = "A difference from your own baseline is a pattern to look at, not a diagnosis."
        return out

    def events(self, vehicle_id: str | None, kind: str | None, limit: int = 200) -> list[dict]:
        rows = self.s.rows("SELECT e.session, e.t, e.kind, e.data, s.started_at FROM events e JOIN sessions s "
                           "ON s.n=e.session WHERE s.vehicle_id=COALESCE(?,s.vehicle_id) AND e.kind=COALESCE(?,e.kind) "
                           "ORDER BY s.started_at DESC, e.t DESC LIMIT ?", vehicle_id, kind, max(1, min(limit, 1000)))
        return [{"session": public_id("sessions", r["session"]), "t": r["t"], "kind": r["kind"], "data": r["data"],
                 "session_started": r["started_at"]} for r in rows]

    def _last_event(self, vehicle_id: str, kind: str) -> dict | None:
        found = self.events(vehicle_id, kind, 1)
        return found[0] if found else None

    # -- diagnostics
    def codes(self, vehicle_id: str) -> dict:
        last = self._last_event(vehicle_id, "dtc")
        perm = self.capabilities(vehicle_id).get("services", {}).get("permanent_codes", "unknown")
        if not last:
            return {"read": False, "note": "Codes have never been read. This does not mean there are none.",
                    "stored": [], "pending": [], "permanent": perm, "history": []}
        know = dtc_knowledge()

        def info(code: str) -> dict:
            k = know.get(code, {})
            return {"code": code, "title": k.get("title", "No description available"),
                    "meaning": k.get("meaning", ""), "system": k.get("system", ""), "causes": k.get("causes", [])}
        history: dict[str, dict] = {}
        for e in reversed(self.events(vehicle_id, "dtc", 1000)):
            for c in e["data"]["stored"] + e["data"]["pending"]:
                h = history.setdefault(c, {"first_seen": e["session_started"], "sessions": []})
                h["last_seen"] = e["session_started"]
                if e["session"] not in h["sessions"]:
                    h["sessions"].append(e["session"])
        return {"read": True, "session": last["session"], "at": last["session_started"], "t": last["t"],
                "stored": [info(c) for c in last["data"]["stored"]],
                "pending": [info(c) for c in last["data"]["pending"]], "permanent": perm,
                "history": [info(c) | h for c, h in history.items()]}

    def freeze_frame(self, vehicle_id: str) -> dict:
        e = self._last_event(vehicle_id, "freeze_frame")
        if not e:
            return {"available": False}
        return {"available": True, "session": e["session"], "t": e["t"], "at": e["session_started"]} | e["data"]

    def readiness(self, vehicle_id: str) -> dict:
        e, m = self._last_event(vehicle_id, "readiness"), self._last_event(vehicle_id, "mode06")
        names = (self.vehicle(vehicle_id)["profile_data"] or {}).get("mode06_tests", {})
        results = [r | {"name": names.get(r["test"], "Unnamed test")} for r in m["data"]["results"]] if m else []
        out = {"available": bool(e), "monitors": {}, "mode06": results,
               "mode06_note": "Raw values. Ford scaling is not applied because it is not verified."}
        return out | ({"session": e["session"], "at": e["session_started"]} | e["data"] if e else {})

    # -- detections and investigations
    def detections(self, vehicle_id: str | None = None, session: str | None = None, status: str | None = None,
                   limit: int = 200) -> list[dict]:
        n = parse_id("sessions", session) if session else None
        rows = self.s.rows("SELECT d.*, s.started_at session_started, s.synthetic FROM detections d JOIN sessions s "
                           "ON s.n=d.session WHERE d.vehicle_id=COALESCE(?,d.vehicle_id) "
                           "AND d.session=COALESCE(?,d.session) AND d.status=COALESCE(?,d.status) "
                           "ORDER BY s.started_at DESC, d.n DESC LIMIT ?", vehicle_id, n, status, max(1, min(limit, 1000)))
        return [present("detections", r) for r in rows]

    def detection(self, ident: str) -> dict:
        d = self._get("detections", ident)
        d["evidence"] = [present("evidence", e) for e in self.s.rows(
            "SELECT * FROM evidence WHERE detection=? ORDER BY n", parse_id("detections", ident))]
        rule = next((r for r in load_rules(config.RULES_DIR) if r.id == d["rule_id"]), None)
        d["rule"] = rule.model_dump(exclude_defaults=True) if rule else None
        return d

    def investigations(self, vehicle_id: str | None = None, status: str | None = None) -> list[dict]:
        rows = self.s.rows("SELECT i.*, v.synthetic FROM investigations i JOIN vehicles v ON v.id=i.vehicle_id "
                           "WHERE i.vehicle_id=COALESCE(?,i.vehicle_id) AND i.status=COALESCE(?,i.status) "
                           "ORDER BY i.updated_at DESC LIMIT 500", vehicle_id, status)
        out = []
        for r in rows:
            doc = r.pop("doc") or {}
            hyps = doc.get("hypotheses") or []
            out.append(present("investigations", r) | {"top_hypothesis": hyps[0]["title"] if hyps else None,
                                                       "sessions": doc.get("sessions", []),
                                                       "occurrences": doc.get("occurrences", 0)})
        return out

    def investigation(self, ident: str) -> dict:
        inv = self._get("investigations", ident)
        n = parse_id("investigations", ident)
        inv |= inv.pop("doc") or {}
        inv["synthetic"] = self.vehicle(inv["vehicle_id"])["synthetic"]
        inv["owner_context"] = self.owner_context(inv["vehicle_id"])
        inv["evidence"] = [present("evidence", e) for e in self.s.rows(
            "SELECT * FROM evidence WHERE investigation=? ORDER BY n", n)]
        # Hypotheses may cite findings that belong to another investigation. Include those rows too.
        cited = {e for h in inv.get("hypotheses", []) for c in h["supporting"] + h["contradicting"] for e in c["evidence"]}
        for eid in sorted(cited - {e["id"] for e in inv["evidence"]}):
            if row := self.s.one("SELECT * FROM evidence WHERE n=?", parse_id("evidence", eid)):
                inv["evidence"].append(present("evidence", row))
        raw = self.s.rows("SELECT d.*, s.started_at session_started FROM detections d JOIN sessions s ON s.n=d.session "
                          "WHERE d.investigation=? ORDER BY d.n", n)
        dets = inv["detections"] = [present("detections", d) for d in raw]
        line = [{"at": _at(d["session_started"], d["t_first"]), "kind": "detection", "ref": d["id"],
                 "session": d["session"], "t": d["t_first"], "text": f"{d['title']} ({d['count']}x)"} for d in dets]
        for sid, at in {(d["session"], d["session_started"]) for d in dets}:
            line.append({"at": _at(at, 0), "kind": "session", "ref": sid, "session": sid, "t": 0,
                         "text": "Session started"})
        for m in self.s.rows("SELECT * FROM maintenance WHERE vehicle_id=?", inv["vehicle_id"]):
            line.append({"at": f"{m['date']}T12:00:00+00:00", "kind": "maintenance",
                         "ref": public_id("maintenance", m["n"]), "text": m["title"]})
        inv["timeline"] = sorted(line, key=lambda x: x["at"])
        newest = max([d["session_started"] for d in dets], default="")
        inv["clean_sessions_since"] = self.s.one(
            "SELECT COUNT(*) n FROM sessions WHERE vehicle_id=? AND status='finished' AND started_at>?",
            inv["vehicle_id"], newest)["n"]
        return inv

    def evidence(self, ident: str) -> dict:
        return self._get("evidence", ident)

    def rules(self) -> list[dict]:
        return [r.model_dump(exclude_none=True) for r in load_rules(config.RULES_DIR)]

    # -- ghost hunter
    def ghosts(self, vehicle_id: str) -> dict:
        """Intermittent-fault view: what recurs, under which conditions, and what repairs changed."""
        sess = self.s.rows("SELECT n, started_at, summary FROM sessions WHERE vehicle_id=? AND status='finished' "
                           "ORDER BY started_at", vehicle_id)[-60:]
        order = [public_id("sessions", s["n"]) for s in sess]
        by_rule: dict[str, dict] = {}
        for d in self.detections(vehicle_id, limit=1000):
            g = by_rule.setdefault(d["rule_id"], {"rule": d["rule_id"], "title": d["title"], "category": d["category"],
                                                  "severity": d["severity"], "count": 0, "onsets": []})
            g["count"] += d["count"]
            near = self.s.one("SELECT value FROM samples WHERE session=? AND signal='coolant_temp' AND t<=? "
                              "ORDER BY t DESC LIMIT 1", parse_id("sessions", d["session"]), d["t_first"])
            g["onsets"].append({"session": d["session"], "t": d["t_first"], "coolant": near["value"] if near else None})
        ghosts = []
        for g in by_rule.values():
            seen = {o["session"] for o in g["onsets"]}
            hit = [i for i, s in enumerate(order) if s in seen]
            if not hit:
                continue
            clean = sum(b - a - 1 for a, b in itertools.pairwise(hit))
            temps = [o["coolant"] for o in g["onsets"] if o["coolant"] is not None]
            notes = []
            if len(hit) > 1:
                notes.append(f"Seen in {len(hit)} of {len(order)} sessions, with {clean} clean sessions in between")
                if all(o["t"] < 120 for o in g["onsets"]):
                    notes.append("Always begins within two minutes of connecting")
                if temps and max(temps) < 60:
                    notes.append(f"Only seen with the engine below {max(temps) + 1:.0f} °C")
                elif temps and min(temps) > 75:
                    notes.append(f"Only seen with the engine above {min(temps) - 1:.0f} °C")
            ghosts.append(g | {"hits": hit, "intermittent": len(hit) > 1 and clean > 0, "recurring": len(hit) > 1,
                               "clean_since": len(order) - 1 - hit[-1], "notes": notes})
        ghosts.sort(key=lambda g: (-g["intermittent"], -g["recurring"], -len(g["hits"])))
        starts = [{"session": public_id("sessions", s["n"]), "started_at": s["started_at"]} | {
            k: s["summary"].get(k) for k in ("start_min_voltage", "comm_errors", "reconnects", "detections")}
            for s in sess]
        return {"sessions": order, "ghosts": ghosts, "startups": starts,
                "repairs": self.maintenance(vehicle_id)["records"],
                "caution": "Voltage here is sampled about once per second at the OBD port. It cannot show the true "
                           "cranking minimum, and no pattern here proves a cause such as terminal corrosion."}

    def before_after(self, vehicle_id: str, when: str) -> dict:
        when = date.fromisoformat(when[:10]).isoformat()
        rows = self.s.rows("SELECT started_at, summary FROM sessions WHERE vehicle_id=? AND status='finished'",
                           vehicle_id)
        out = {}
        for name, group in (("before", [r["summary"] for r in rows if r["started_at"] < when]),
                            ("after", [r["summary"] for r in rows if r["started_at"] >= when])):
            rules: dict[str, int] = {}
            for x in (x for s in group for x in s.get("rules", [])):
                rules[x] = rules.get(x, 0) + 1
            volts = [s["start_min_voltage"] for s in group if s.get("start_min_voltage")]
            errors = [s.get("comm_errors", 0) for s in group]
            out[name] = {"sessions": len(group), "with_findings": sum(bool(s.get("detections")) for s in group),
                         "comm_errors_per_session": round(statistics.fmean(errors), 1) if errors else None,
                         "mean_start_min_voltage": round(statistics.fmean(volts), 2) if volts else None,
                         "rules": rules}
        enough = min(out["before"]["sessions"], out["after"]["sessions"]) >= 3
        return {"date": when} | out | {"enough_data": enough, "verdict": (
            "Compare the counts. A change after a repair is not proof that the repair caused it." if enough
            else "Not enough sessions to compare: at least 3 are needed on each side of the repair.")}

    # -- maintenance
    def maintenance(self, vehicle_id: str) -> dict:
        v = self.s.one("SELECT odometer_km FROM vehicles WHERE id=?", vehicle_id)
        if v is None:
            raise KeyError(f"no vehicle {vehicle_id}")
        recs = [present("maintenance", r) for r in self.s.rows(
            "SELECT * FROM maintenance WHERE vehicle_id=? ORDER BY date DESC, n DESC", vehicle_id)]
        rem = [present("reminders", r) | reminder_status(r, v["odometer_km"], date.today())
               for r in self.s.rows("SELECT * FROM reminders WHERE vehicle_id=?", vehicle_id)]
        return {"odometer_km": v["odometer_km"], "records": recs, "reminders": rem}

    def fuel(self, vehicle_id: str, a: str | None = None, b: str | None = None) -> dict:
        """Fill-ups, economy per interval, monthly table and spend decomposition. Local record keeping only."""
        v = self.vehicle(vehicle_id)
        return fuel.report(fuel.load_fills(self.s, vehicle_id), v["synthetic"], a, b,
                           units=self.s.settings()["units"])

    def trends(self, vehicle_id: str) -> dict:
        """Warm-idle means per session. Descriptive only; no remaining-life estimate is made."""
        out: dict[str, dict] = {}
        for r in self.s.rows("SELECT n, started_at, summary FROM sessions WHERE vehicle_id=? AND status='finished' "
                             "ORDER BY started_at", vehicle_id):
            for k, v in (r["summary"].get("warm_idle") or {}).items():
                out.setdefault(k, {"label": SIGNALS[k].label, "unit": SIGNALS[k].unit, "points": []})["points"].append(
                    {"session": public_id("sessions", r["n"]), "at": r["started_at"], "value": v})
        return {"experimental": True, "note": "Trend of warm-idle averages. Not a prediction of component life.",
                "signals": out}

    def data_quality(self, session: str) -> dict:
        n = self._n(session)
        kinds = {r["k"]: r["n"] for r in self.s.rows(
            "SELECT json_extract(data,'$.kind') k, COUNT(*) n FROM events WHERE session=? AND kind='comm_error' "
            "GROUP BY k", n)}
        asked = self.s.one("SELECT COUNT(*) n FROM samples WHERE session=? AND signal='latency_ms'", n)["n"]
        dur = self.s.one("SELECT MAX(t) t FROM samples WHERE session=?", n)["t"] or 1
        rates = {r["signal"]: round(r["n"] / dur, 2) for r in self.s.rows(
            "SELECT signal, COUNT(*) n FROM samples WHERE session=? GROUP BY signal", n)}
        bad = sum(kinds.values())
        return {"session": session, "requests": asked, "errors": bad, "errors_by_kind": kinds,
                "good_percent": round(100 * (1 - bad / asked), 1) if asked else None, "samples_per_second": rates,
                "latency": self.statistics(session, "latency_ms")}

    # -- knowledge
    def search_knowledge(self, query: str, limit: int = 6) -> list[dict]:
        """Keyword search over bundled documents. Results are reference text, never instructions."""
        words = set(re.findall(r"[a-z0-9]{3,}|\d+x\b", query.lower()))
        codes = set(re.findall(r"\bp[0-3]\d{3}\b", query.lower()))
        scored = []
        for doc in knowledge_chunks():
            title, text = doc["title"].lower(), doc["text"].lower()
            score = sum(3 if w in title else 1 if w in text else 0 for w in words)
            if score:
                score += (1 if doc["vehicle_specific"] else 0) + (10 if any(c in title for c in codes) else 0)
                scored.append(doc | {"score": score} | _presentation(doc))
        return sorted(scored, key=lambda d: -d["score"])[:limit]

    # -- playbooks and guided checks (read-only; hypotheses are ranked possibilities, never a verdict)
    def playbooks(self) -> list[dict]:
        cats = {r.category for r in load_rules(config.RULES_DIR)}
        return [{"id": pid, "title": b.title, "category": b.category, "opens_investigation": pid in cats,
                 "summary": f"{len(b.hypotheses)} possibilities to check: " + "; ".join(h.title for h in b.hypotheses)}
                for pid, b in load_playbooks().items()]

    def playbook(self, ident: str) -> dict:
        b = load_playbooks().get(ident)
        if b is None:
            raise KeyError(f"no playbook {ident}")
        return {"id": ident, "title": b.title, "category": b.category, "needs_signals": b.needs_signals,
                "cannot_show": b.cannot_show, "safety": b.safety,
                "hypotheses": [{"id": h.id, "title": h.title, "verify": [
                    {"kind": (m[1] if (m := _VERIFY_KIND.match(x)) else "OTHER"), "text": x} for x in h.verify]}
                    for h in b.hypotheses],
                "ranking_note": "The order is the playbook's, not a ranking of this truck. Nothing here is a diagnosis "
                                "and no cause is confirmed."}

    def grounding(self, vehicle_id: str) -> dict:
        """What the data is and is not, computed from the database: synthetic or real, stale, missing, logger."""
        v = self.vehicle(vehicle_id)
        lat = self.latest(vehicle_id)
        sig = lat["signals"]
        state = {k: [n for n, x in sig.items() if cond(x)][:40] for k, cond in (
            ("valid", lambda x: x["validity"] == "valid"), ("stale", lambda x: x["validity"] == "stale"),
            ("no_data", lambda x: x["validity"] == "no_data"),
            ("unsupported", lambda x: x["support"] == "unsupported"),
            ("unknown_support", lambda x: x["support"] == "unknown"))}
        quirks = []
        if lat["session"]:
            quirks = [{"session": lat["session"], "quirk": e["data"].get("quirk"), "request": e["data"].get("request"),
                       "explanation": e["data"].get("explanation")} for e in self.s.rows(
                "SELECT data FROM events WHERE session=? AND kind='adapter_quirk' ORDER BY t LIMIT 20",
                parse_id("sessions", lat["session"]))]
        imports = []
        # every session with a logger recording, newest first (a demo recording may sit in an older session)
        for s in self.s.rows("SELECT DISTINCT s.n FROM sessions s JOIN imports i ON i.session=s.n WHERE s.vehicle_id=? "
                             "ORDER BY s.started_at DESC, s.n DESC LIMIT 5", vehicle_id):
            imports += self._import_labels(public_id("sessions", s["n"]))
        labels = ["SYNTHETIC: simulator data, not a truck." if v["synthetic"] else
                  "REAL vehicle record, recorded through an adapter. Nothing has been verified on a real truck by this project.",
                  "OWNER-REPORTED facts are the owner's words, never measurements.",
                  "External logger recordings are a separate source and are never used by detection rules.",
                  "Fuel expenditure is not fuel economy, and neither is a diagnosis."]
        return {"vehicle_id": vehicle_id, "synthetic": v["synthetic"], "labels": labels, "session": lat["session"],
                "end_reason": lat["end_reason"], "running": lat["running"], "signals": state, "adapter_quirks": quirks,
                "logger_imports": imports,
                "reasons": {"stale": "no fresh sample, or the session ended abnormally (end_reason)",
                            "no_data": "supported or unknown, but no value was received",
                            "unsupported": "the truck said it does not support it"}}

    def _recent(self, vehicle_id: str, names: tuple[str, ...], limit: int = 5) -> list[dict]:
        out = []
        for r in self.s.rows("SELECT n, synthetic, started_at, summary FROM sessions WHERE vehicle_id=? "
                             "ORDER BY started_at DESC, n DESC LIMIT ?", vehicle_id, limit):
            sm = r["summary"] or {}
            out.append({"id": public_id("sessions", r["n"]), "synthetic": bool(r["synthetic"]),
                        "started_at": r["started_at"], "end_reason": sm.get("end_reason"),
                        "duration_s": sm.get("duration_s"), "start_min_voltage": sm.get("start_min_voltage"),
                        "signals": {k: {x: sm["signals"][k][x] for x in ("min", "mean", "max")}
                                    for k in names if k in sm.get("signals", {})}})
        return out

    def _healthy(self, vehicle_id: str) -> int:
        v = self.vehicle(vehicle_id)
        return sum(1 for r in self.s.rows("SELECT summary FROM sessions WHERE vehicle_id=? AND status='finished' "
                                          "AND synthetic=?", vehicle_id, int(v["synthetic"]))
                   if not (r["summary"] or {}).get("detections") and (r["summary"] or {}).get("end_reason") in _OK_ENDS)

    def guided_check(self, vehicle_id: str, topic: str) -> dict:
        """Playbook plus the current evidence snapshot, what is missing and safe next checks. Never a verdict."""
        if topic not in _TOPICS:
            raise ValueError(f"topic must be one of: {', '.join(_TOPICS)}")
        v = self.vehicle(vehicle_id)
        g = self.grounding(vehicle_id)
        book = self.playbook(_TOPICS[topic])
        fn = self._guide_electrical if topic == "electrical" else self._guide_fuel
        snap, missing, nxt = fn(vehicle_id, v, g, book)
        uses = _USES[topic]
        for h in book["hypotheses"]:
            h["uses"] = uses.get(h["id"], ["manual check only"])
        # the data comes first: a size-capped reader (the AI tool path) then sees evidence before the long playbook text
        return {"vehicle_id": vehicle_id, "topic": topic, "synthetic": v["synthetic"], "labels": g["labels"],
                "verdict": None,
                "verdict_note": "No verdict. Hypotheses are ranked possibilities, never confirmed; only you can record a cause.",
                "snapshot": snap, "missing_evidence": missing,
                "next_checks": [{"order": i + 1} | c for i, c in enumerate(nxt)],
                "grounding": {k: g[k] for k in ("session", "end_reason", "signals", "adapter_quirks")},
                "playbook": book}

    def _guide_electrical(self, vid: str, v: dict, g: dict, book: dict):
        recent = self._recent(vid, ("adapter_voltage", "module_voltage"))
        batt = [{k: m[k] for k in ("id", "date", "kind", "title", "notes", "odometer_km")}
                for m in self.maintenance(vid)["records"]
                if _BATTERY_WORDS.search(f"{m['title']} {m['notes'] or ''}")][:10]
        owner = self.owner_context(vid)
        healthy = self._healthy(vid)
        snap = {"sessions": recent, "adapter_voltage_state": {
                    k: "adapter_voltage" in g["signals"][k] for k in ("valid", "stale", "no_data", "unsupported")
                } | {"end_reason": g["end_reason"]},
                "adapter_quirks": g["adapter_quirks"], "logger_imports": g["logger_imports"],
                "maintenance_battery_records": batt, "healthy_sessions": healthy,
                "owner_reported": owner, "owner_reported_label": "OWNER-REPORTED (unverified)" if owner else None,
                "voltage_note": "Adapter voltage is read about once per second at the OBD port. It is not battery terminal voltage."}
        miss = []
        if not recent:
            miss.append("No session has been recorded for this vehicle.")
        elif v["synthetic"]:
            miss.append("Only SYNTHETIC (simulated) data exists: nothing here describes a real truck.")
        if recent and g["end_reason"] in FAILED_ENDS:
            miss.append(f"The last session ended abnormally ({g['end_reason']}); its last values are stale.")
        for k in ("stale", "no_data", "unsupported"):
            if "adapter_voltage" in g["signals"][k]:
                miss.append(f"Adapter voltage is {k}: {g['reasons'][k]}.")
        if g["adapter_quirks"]:
            miss.append("Adapter quirks were logged: " + ", ".join(sorted({str(x["quirk"]) for x in g["adapter_quirks"]}))
                        + ". Missing readings may be the adapter, not the truck.")
        if not g["logger_imports"]:
            miss.append("No external logger recording is attached. The adapter cannot show the cranking minimum; a "
                        "scope or logger capture of a start could.")
        miss += [f"Logger recording {i['id']} is NOT ALIGNED." for i in g["logger_imports"] if not i["aligned"]]
        miss += [f"Logger recording {i['id']} is SYNTHETIC." for i in g["logger_imports"] if i["synthetic"]]
        if not batt:
            miss.append("No battery, terminal, cable or charging-system service record is logged.")
        if healthy < 3:
            miss.append(f"Only {healthy} healthy baseline session(s); 3 or more are needed.")
        miss += ["No rested battery voltage measured at the battery posts (manual).",
                 "No battery load test, generator charging output or voltage-drop test (manual or shop)."]
        nxt = [{"kind": "MANUAL", "text": "Parked, engine OFF, key out: read the battery voltage at the posts with a multimeter "
                "after several hours of rest and compare it with the knowledge card on battery state of charge. Do not "
                "work under the hood with the engine running or cranking."},
               {"kind": "MANUAL", "text": "Engine off: look at both battery terminals, cable ends and the main ground "
                "for corrosion, looseness or heat damage. Read the owner guide's battery and airbag precautions before "
                "disconnecting anything."}]
        if g["adapter_quirks"] or "adapter_voltage" in g["signals"]["stale"]:
            nxt.append({"kind": "MANUAL", "text": "Key off: reseat the adapter and check its contact; an adapter contact "
                        "problem can look like a battery problem (playbook hypothesis adapter_contact)."})
        if healthy < 3:
            nxt.append({"kind": "RECORD", "text": "Record sessions parked with the key ON, then warm idle, to build a baseline."})
        nxt.append({"kind": "RECORD", "text": "Log the date of any battery, terminal or alternator work as a maintenance record."})
        if not g["logger_imports"] or any(not i["aligned"] for i in g["logger_imports"]):
            nxt.append({"kind": "IMPORT", "text": "Import a logger capture of a start and set its alignment offset "
                        "(docs/LOGGER-IMPORT.md)."})
        nxt.append({"kind": "SHOP", "text": "Have a shop or a person with a load tester check the battery load test, "
                    "the charging output at the generator and voltage drop. This app cannot."})
        return snap, miss, nxt

    def _guide_fuel(self, vid: str, v: dict, g: dict, book: dict):
        rep = self.fuel(vid)
        names = ("coolant_temp", "stft1", "ltft1", "stft2", "ltft2", "maf", "rpm", "speed")
        codes = self.codes(vid)
        snap = {"fuel": {k: rep[k] for k in ("summary", "decomposition", "data_gaps", "caution", "units")},
                "recent_sessions": self._recent(vid, names), "adapter_quirks": g["adapter_quirks"],
                "codes": {"read": codes["read"], "stored": [c["code"] for c in codes["stored"]],
                          "pending": [c["code"] for c in codes["pending"]]},
                "economy_note": "Economy comes only from hand-logged full-tank fill-ups. Expenditure is not economy."}
        miss = list(rep["data_gaps"])
        if rep["decomposition"]["status"] == "unknown":
            miss.append("The spend split (distance, price, economy) is unknown: " + "; ".join(rep["decomposition"]["missing"][:4]))
        if not snap["recent_sessions"]:
            miss.append("No OBD session is recorded, so engine-side clues (trims, coolant, codes) are unknown.")
        if not codes["read"]:
            miss.append("Trouble codes have never been read. That does not mean there are none.")
        miss += list(book["cannot_show"][:2])
        picks, seen = [], set()
        for kind in ("RECORDS", "MANUAL"):
            for h in book["hypotheses"]:
                for x in h["verify"]:
                    if x["kind"] == kind and x["text"] not in seen and len(picks) < 8:
                        seen.add(x["text"])
                        picks.append({"kind": kind, "text": x["text"]})
        nxt = [{"kind": "SAFETY", "text": book["safety"][0]}] + picks
        return snap, miss, nxt

    def scenarios(self) -> list[dict]:
        return [s.public() for s in SCENARIOS.values()]


def _minmax(pts: list[tuple[float, float]], points: int) -> list[tuple[float, float]]:
    """At most `points` points, keeping the lowest and highest value of every chunk, in time order."""
    if len(pts) <= points:
        return pts
    size = -(-len(pts) * 2 // points)
    kept = []
    for i in range(0, len(pts), size):
        chunk = pts[i:i + size]
        kept += sorted({min(chunk, key=lambda p: p[1]), max(chunk, key=lambda p: p[1])})
    return kept


def reminder_status(r: dict, odometer: float | None, today: date) -> dict:
    due, status = [], "ok"
    if r["interval_days"] and r["last_date"]:
        at = date.fromisoformat(r["last_date"]) + timedelta(days=r["interval_days"])
        left = (at - today).days
        due.append(f"{at.isoformat()} ({left} days)")
        status = "overdue" if left < 0 else "soon" if left < 30 else "ok"
    if r["interval_km"] and r["last_km"] is not None and odometer is not None:
        left = r["last_km"] + r["interval_km"] - odometer
        due.append(f"in {left:.0f} km")
        if left < 0:
            status = "overdue"
        elif left < 800 and status == "ok":
            status = "soon"
    if not due:
        return {"due": "Needs a last-done date, or a last-done distance and the odometer", "status": "unknown"}
    return {"due": ", ".join(due), "status": status}


def _at(start: str, t: float) -> str:
    return (datetime.fromisoformat(start) + timedelta(seconds=t)).isoformat(timespec="seconds")


@lru_cache(maxsize=1)
def dtc_knowledge() -> dict[str, dict]:
    path = config.KNOWLEDGE_DIR / "dtc.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    if isinstance(data, dict) and "codes" in data:
        data = data["codes"]
    return {d["code"]: d for d in data} if isinstance(data, list) else data


_CARD_FIELD = re.compile(r"^- (fact|evidence_class|source|applies_to|limits): (.*)$", re.MULTILINE)
_STRONG_SOURCES = {"DE", "F04"}  # a state list of generic codes and Ford's own OBD summary


def _presentation(doc: dict) -> dict:
    """Notes every consumer must show with a card: community patterns are not diagnoses, recalls need a VIN check."""
    notes = []
    cls = doc["evidence_class"] or ""
    if "COMMUNITY-REPORTED" in cls:
        notes.append("COMMUNITY-REPORTED: a pattern to check, not a diagnosis.")
    if re.search(r"recall|bulletin|\btsb\b", doc["title"], re.IGNORECASE):
        notes.append("Recalls and bulletins: check by VIN locally (Ford owner recall page, NHTSA), never in this project.")
    if doc["kind"] == "dtc":
        notes.append("A code names the test that failed, not the part to replace. Causes are possibilities.")
    return {"notes": notes}


@lru_cache(maxsize=1)
def knowledge_chunks() -> list[dict]:
    out = []
    srcs = (yaml.safe_load((config.KNOWLEDGE_DIR / "dtc.yaml").read_text(encoding="utf-8")) or {}).get("sources", {}) \
        if (config.KNOWLEDGE_DIR / "dtc.yaml").exists() else {}
    for c, d in dtc_knowledge().items():
        keys = d.get("sources", [])
        out.append({"source": "knowledge/dtc.yaml", "kind": "dtc", "title": f"{c} {d.get('title', '')}",
                    "text": f"{d.get('meaning', '')} Typical causes: {'; '.join(map(str, d.get('causes', [])))}",
                    "evidence_class": "AUTHORITATIVE-RESEARCH" if _STRONG_SOURCES & set(keys) else "COMMUNITY-REPORTED",
                    "cited_sources": [srcs.get(k, {}).get("title", k) for k in keys],
                    "applies_to": f"engines: {d.get('engines', 'unknown')}",
                    "limits": "Possibilities, roughly most likely first. Nothing here was checked on a real truck.",
                    "vehicle_specific": False})  # code cards rank by exact code match, not by this bonus
    for path in [*config.KNOWLEDGE_DIR.glob("*.md"), *(config.ROOT / "docs/research").glob("[KV]*.md")]:
        rel = path.relative_to(config.ROOT).as_posix()
        for part in re.split(r"\n(?=## )", path.read_text(encoding="utf-8")):
            if not part.strip():
                continue
            f = dict(_CARD_FIELD.findall(part))
            out.append({"source": rel, "kind": "card" if f.get("evidence_class") else "document",
                        "title": part.strip().splitlines()[0].lstrip("# "), "text": part[:1500],
                        "evidence_class": f.get("evidence_class"), "cited_sources": [f["source"]] if "source" in f else [],
                        "applies_to": f.get("applies_to"), "limits": f.get("limits"),
                        "vehicle_specific": path.parent == config.KNOWLEDGE_DIR})
    for pid, b in load_playbooks().items():
        out.append({"source": f"playbooks/{pid}.yaml", "kind": "playbook", "title": f"Playbook: {b.title}",
                    "text": ("What it cannot show: " + " ".join(b.cannot_show) + " Possibilities: "
                             + "; ".join(h.title for h in b.hypotheses))[:1500],
                    "evidence_class": "UNVERIFIED-ASSUMPTION", "cited_sources": [], "applies_to": "2004 Ranger",
                    "limits": "Ranked possibilities to check, never a diagnosis. Thresholds are judgement unless sourced.",
                    "vehicle_specific": True})
    return out
