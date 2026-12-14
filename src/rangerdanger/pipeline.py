"""Session pipeline: collector output -> database -> detection -> investigation -> live subscribers."""
from __future__ import annotations

import hashlib
import itertools
import statistics
import threading
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import config
from .clock import RealClock, SimClock
from .collector import Collector
from .detection.engine import Context, Firing, RuleEngine
from .detection.rules import Rule, load_rules
from .identify import suggest_engine
from .investigation.investigator import Investigator
from .protocol.signals import SIGNALS
from .safety import GuardedTransport
from .simulator.scenarios import SCENARIOS
from .simulator.vehicle import SimulatedLink
from .store import REAL_VEHICLE, SIM_VEHICLE, Store, now_iso, public_id

HISTORY_SESSIONS = 20


def build_context(store: Store, vehicle_id: str, caps: dict, before: int) -> Context:
    prior = store.rows("SELECT n, summary FROM sessions WHERE vehicle_id=? AND n<? AND status='finished' "
                       "ORDER BY started_at DESC LIMIT ?", vehicle_id, before, HISTORY_SESSIONS)
    values: dict[str, list[float]] = {}
    for s in prior:
        if not s["summary"].get("detections"):  # learn "normal" only from sessions without findings
            for sig, v in (s["summary"].get("warm_idle") or {}).items():
                values.setdefault(sig, []).append(v)
    vehicle = store.one("SELECT engine FROM vehicles WHERE id=?", vehicle_id) or {}
    return Context(
        supported={k for k, v in caps.get("signals", {}).items() if v == "supported"},
        engine=vehicle.get("engine") or "unconfirmed",
        baselines={k: (statistics.fmean(v), statistics.pstdev(v), len(v)) for k, v in values.items() if len(v) > 1},
        dtc_history=[set(s["summary"].get("codes", [])) for s in prior],
        rule_history=[set(s["summary"].get("rules", [])) for s in prior],
    )


def warm_idle(store: Store, session: int) -> dict[str, float]:
    """Mean of each signal while warm and stationary: the basis for baselines and session comparison."""
    by: dict[str, list[tuple[float, float]]] = {}
    for r in store.rows("SELECT signal, t, value FROM samples WHERE session=? ORDER BY t", session):
        by.setdefault(r["signal"], []).append((r["t"], r["value"]))
    spans, start, state, last = [], None, {"rpm": 0.0, "speed": 1.0, "coolant_temp": 0.0}, 0.0
    merged = sorted((t, s, v) for s in state for t, v in by.get(s, []))
    for t, s, v in merged:
        state[s], last = v, t
        ok = state["rpm"] > 400 and state["speed"] < 1 and state["coolant_temp"] > 75
        if ok and start is None:
            start = t + 5  # let things settle
        elif not ok and start is not None:
            spans.append((start, t))
            start = None
    if start is not None:
        spans.append((start, last))
    out = {}
    for s, pts in by.items():
        if s in ("latency_ms", "engine_on_s", "stft1", "stft2", "run_time", "fuel_status", "mil_distance"):
            continue
        vals = [v for t, v in pts if any(a <= t <= b for a, b in spans)]
        if len(vals) >= 5:
            out[s] = round(statistics.fmean(vals), 3)
    return out


def summarize(store: Store, session: int) -> dict:
    stats = {r["signal"]: {k: round(r[k], 3) for k in ("min", "max", "mean")} | {"n": r["n"]} for r in store.rows(
        "SELECT signal, MIN(value) min, MAX(value) max, AVG(value) mean, COUNT(*) n FROM samples "
        "WHERE session=? GROUP BY signal", session)}
    codes, comm = set(), 0
    for e in store.rows("SELECT kind, data FROM events WHERE session=?", session):
        if e["kind"] == "dtc":
            codes |= set(e["data"]["stored"]) | set(e["data"]["pending"])
        comm += e["kind"] == "comm_error"
    start = store.one("SELECT MIN(value) v FROM samples WHERE session=? AND signal='adapter_voltage' AND t<30", session)
    speed = store.rows("SELECT t, value FROM samples WHERE session=? AND signal='speed' ORDER BY t", session)
    km = sum((a["value"] + b["value"]) / 2 * (b["t"] - a["t"]) / 3600
             for a, b in itertools.pairwise(speed) if b["t"] - a["t"] < 10)
    dets = store.rows("SELECT rule_id FROM detections WHERE session=?", session)
    last = store.one("SELECT MAX(t) t FROM samples WHERE session=?", session)
    frames = store.one("SELECT COUNT(*) n FROM frames WHERE session=? AND request NOT LIKE 'AT%'", session)
    return {"signals": stats, "warm_idle": warm_idle(store, session), "codes": sorted(codes), "comm_errors": comm,
            "reconnects": store.one("SELECT COUNT(*) n FROM events WHERE session=? AND kind='disconnect'", session)["n"],
            "requests": frames["n"], "start_min_voltage": start["v"] if start else None,
            "distance_km": round(km, 2), "duration_s": round(last["t"] or 0, 1),
            "detections": len(dets), "rules": sorted({d["rule_id"] for d in dets})}


class Session:
    """One recording. Implements the collector's Sink."""

    def __init__(self, store: Store, vehicle_id: str, rules: list[Rule], *, source: str, synthetic: bool,
                 scenario: str | None = None, seed: int | None = None, started_at: str | None = None,
                 publish: Callable[[dict], None] | None = None) -> None:
        self.store, self.vehicle_id, self.rules = store, vehicle_id, rules
        self.publish = publish or (lambda m: None)
        self.synthetic = synthetic
        self.closed = False
        self.n = store.insert("sessions", vehicle_id=vehicle_id, started_at=started_at or now_iso(),
                              status="running", source=source, synthetic=int(synthetic), scenario=scenario, seed=seed)
        self.id = public_id("sessions", self.n)
        self.engine: RuleEngine | None = None
        self.investigator = Investigator(store)
        self.latest: dict[str, tuple[float, float]] = {}
        self.recent: deque = deque(maxlen=50)
        self._samples: list = []
        self._frames: list = []
        self._early: list = []
        self._evaluated = self._published = -1.0
        self._pending: dict[str, list] = {}

    # -- Sink
    def sample(self, t: float, signal: str, value: float) -> None:
        t = round(t, 3)
        self._samples.append((t, signal, value))
        self.latest[signal] = (t, value)
        self._pending[signal] = [t, value]
        if self.engine:
            self.engine.sample(t, signal, value)
        else:
            self._early.append((t, signal, value))

    def frame(self, t: float, request: str, response: str, latency_ms: float) -> None:
        self._frames.append((round(t, 3), request, response[:400], latency_ms))

    def event(self, t: float, kind: str, data: dict) -> None:
        self.store.event(self.n, t, kind, data)
        self.recent.append({"t": round(t, 2), "kind": kind, "data": data})
        if self.engine:
            self.engine.event(t, kind, data)
        if kind != "comm_error":
            self.publish({"type": "event", "session": self.id, "t": round(t, 2), "kind": kind, "data": data})

    def connected(self, info: dict) -> None:
        if vin := info.get("vin_masked"):
            self.store.update("vehicles", self.vehicle_id, key="id", vin_masked=vin)
        info["engine_hint"] = suggest_engine(vin, info.get("o2_layout"))
        self.store.update("sessions", self.n, capabilities=info, adapter=info["adapter"]["identity"])
        if self.engine is None:
            self.engine = RuleEngine(self.rules, build_context(self.store, self.vehicle_id, info, self.n))
            for t, s, v in self._early:
                self.engine.sample(t, s, v)
            self._early.clear()
        self.publish({"type": "connected", "session": self.id, "capabilities": info})

    def tick(self, t: float) -> None:
        if t - self._published >= .4:
            self._published = t
            self.publish({"type": "telemetry", "session": self.id, "t": round(t, 2), "synthetic": self.synthetic,
                          "values": self._pending})
            self._pending = {}
        if self.engine and t - self._evaluated >= 1:
            self._evaluated = t
            self.flush()
            for f in self.engine.tick(t):
                self._fire(f)

    def flush(self) -> None:
        if self._samples or self._frames:
            self.store.write_batch(self.n, self._samples, self._frames)
            self._samples, self._frames = [], []

    def _fire(self, f: Firing) -> None:
        prior = self.store.one("SELECT n, count, investigation FROM detections WHERE session=? AND rule_id=?",
                               self.n, f.rule.id)
        if prior:
            det = prior["n"]
            self.store.update("detections", det, count=prior["count"] + 1, t_last=round(f.t, 2), confidence=f.confidence)
        else:
            det = self.store.insert(
                "detections", session=self.n, vehicle_id=self.vehicle_id, rule_id=f.rule.id, title=f.rule.title,
                category=f.rule.category, severity=f.rule.severity, confidence=f.confidence, t_first=round(f.t, 2),
                t_last=round(f.t, 2), count=1, status="open", created_at=now_iso())
        if not prior or prior["count"] < 10:  # keep evidence for the first ten repeats; the count keeps going
            for e in f.evidence:
                self.store.insert("evidence", session=self.n, detection=det, kind=e.kind, stance="supports",
                                  signal=e.signal, t0=round(e.t0, 2), t1=round(e.t1, 2), value=e.value,
                                  statement=e.statement)
        inv = self.investigator.on_detection(det)
        self.publish({"type": "detection", "session": self.id, "id": public_id("detections", det),
                      "rule": f.rule.id, "title": f.rule.title, "severity": f.rule.severity,
                      "confidence": f.confidence, "repeat": bool(prior), "synthetic": self.synthetic,
                      "investigation": public_id("investigations", inv) if inv else None})

    def finish(self, reason: str, ended_at: str | None = None) -> dict:
        self.flush()
        summary = summarize(self.store, self.n) | {"end_reason": reason}
        if self.engine:
            summary["rules_skipped"] = self.engine.skipped
        self.store.update("sessions", self.n, status="finished", ended_at=ended_at or now_iso(), summary=summary)
        self.investigator.on_session_end(self.n)
        self.closed = True  # before the message, so a listener may start the next session at once
        self.publish({"type": "session_end", "session": self.id, "reason": reason})
        return summary


class Runner:
    """Owns the single active session. Only one collector may talk to an adapter at a time."""

    def __init__(self, store: Store, publish: Callable[[dict], None] | None = None, recover: bool = True) -> None:
        self.store, self.publish = store, publish
        self.rules = load_rules(config.RULES_DIR)
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.session: Session | None = None
        # A crash or power loss leaves sessions marked running; close them honestly.
        # Only the process that owns the adapter may do this, hence `recover`.
        for s in store.rows("SELECT n FROM sessions WHERE status='running'") if recover else []:
            store.update("sessions", s["n"], status="finished", ended_at=now_iso(),
                         summary=summarize(store, s["n"]) | {"end_reason": "interrupted"})

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self.session.closed)

    def simulate(self, scenario_id: str, seed: int = 1, speed: float = 0, duration: float | None = None,
                 started_at: str | None = None, background: bool = False) -> Session:
        scenario = SCENARIOS[scenario_id]
        clock = SimClock(speed)
        link = SimulatedLink(scenario, clock, seed)

        def make(stop):
            session = Session(self.store, SIM_VEHICLE, self.rules, source=link.description, synthetic=True,
                              scenario=scenario_id, seed=seed, started_at=started_at, publish=self.publish)
            col = Collector(lambda: GuardedTransport(link, clock, audit=self.store.audit), clock, session, stop)
            return session, col
        ended = None
        length = duration or scenario.duration
        if started_at:
            ended = (datetime.fromisoformat(started_at) + timedelta(seconds=length)).isoformat()
        return self._launch(make, length, background, ended)

    def live(self, port: str, baud: int | None = None) -> Session:
        from .links.serial_link import SerialLink, discover
        clock = RealClock()
        try:  # the port list only reads names; it never opens a port
            usb = next(({"vid": d["vid"], "pid": d["pid"]} for d in discover() if d["port"] == port), None)
        except Exception:  # noqa: BLE001 - a hint is optional
            usb = None
        interval = self.store.settings()["min_request_interval_ms"] / 1000

        def make(stop):
            session = Session(self.store, REAL_VEHICLE, self.rules, source=f"serial:{port}", synthetic=False,
                              publish=self.publish)
            col = Collector(lambda: GuardedTransport(SerialLink(port, baud), clock, interval, self.store.audit),
                            clock, session, stop, usb_hint=usb)
            return session, col
        self.store.audit("live_session_started", port)
        return self._launch(make, None, True, None)

    def _launch(self, make, duration, background, ended_at) -> Session:
        with self._lock:
            if self.running:
                raise RuntimeError("a session is already running; stop it first")
            self._stop = threading.Event()
            session, collector = make(self._stop)
            self.session = session

            def work():
                reason = "error"
                try:
                    reason = collector.run(duration)
                except Exception as exc:  # record it, then let the session close cleanly
                    self.store.event(session.n, session.latest.get("latency_ms", (0, 0))[0], "collector_crash",
                                     {"detail": repr(exc)[:300]})
                    if not background:
                        raise
                finally:
                    session.finish(reason, ended_at)
            if background:
                self._thread = threading.Thread(target=work, name="collector", daemon=True)
                self._thread.start()
        if not background:
            work()
        return session

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=15)

    def _seed_logger_trace(self, session_id: str) -> None:
        """Demo only: attach one SYNTHETIC fast-logger trace so the dashboard can show the overlay."""
        import tempfile

        from .logger_import import import_csv
        from .simulator.logger_trace import write_csv
        with tempfile.TemporaryDirectory() as tmp:
            file = write_csv(Path(tmp) / "synthetic-logger-demo.csv")
            if self.store.one("SELECT n FROM imports WHERE sha256=?", hashlib.sha256(file.read_bytes()).hexdigest()):
                return  # seed-history ran before: the same file cannot be imported twice
            import_csv(self.store, file, session_id, offset_s=60.0, device="synthetic demo trace")

    def seed_history(self) -> list[str]:
        """Two weeks of synthetic history with an intermittent electrical fault and a repair."""
        plan = [(14, "healthy_idle"), (13, "normal_drive"), (12, "warm_start"), (11, "healthy_idle"),
                (9, "intermittent_electrical"), (8, "normal_drive"), (6, "intermittent_electrical"),
                (5, "low_battery"), (4, "intermittent_electrical"), (2, "healthy_idle"), (1, "normal_drive"), (.5, "warm_start")]
        ids = []
        for i, (days, scenario) in enumerate(plan):
            at = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="milliseconds")
            ids.append(self.simulate(scenario, seed=100 + i, started_at=at).id)
        self._seed_logger_trace(ids[7])  # the low_battery session
        day = (datetime.now(UTC) - timedelta(days=3)).date().isoformat()
        self.store.insert("maintenance", vehicle_id=SIM_VEHICLE, date=day, kind="repair",
                          title="Cleaned and tightened battery terminals (synthetic)", notes="Synthetic example entry.")
        self._seed_fillups()
        return ids

    def _seed_fillups(self) -> None:
        """Demo only: six months of SYNTHETIC fill-ups for the simulated vehicle. Runs once."""
        from .fuel import record_fillup
        if self.store.one("SELECT n FROM fillups WHERE vehicle_id=? LIMIT 1", SIM_VEHICLE):
            return
        today, odo, carry = datetime.now(UTC).date(), 84000.0, 0.0
        # (km driven in the month, price per litre, litres per 100 km): spend rises from month 4 on
        plan = [(1000, .95, 11), (1000, .95, 11), (1000, .95, 11), (1000, 1.0, 11), (1500, 1.05, 11.5),
                (2000, 1.30, 12)]
        y, mo = today.year, today.month - 7
        if mo < 1:
            y, mo = y - 1, mo + 12

        def add(day: int, km: float, price: float, per100: float, full=True, missed=False):
            nonlocal odo, carry
            burned = km * per100 / 100
            if missed:  # an unlogged full fill-up happened half way; only the second half is logged
                burned /= 2
            vol = round(burned + carry, 2) if full else round(burned * .5, 2)
            vol = vol or 40.0  # the starting fill
            carry = 0.0 if full else carry + burned - vol
            odo += km
            record_fillup(self.store, SIM_VEHICLE, date=f"{y:04d}-{mo:02d}-{day:02d}", odometer_km=odo, volume_l=vol,
                          total_cost=round(vol * price, 2), full_tank=full, missed_before=missed,
                          fuel_grade="regular (synthetic)", note="Synthetic demo entry.")

        add(24, 0, .95, 11)  # starting full tank, in the month before the plan
        for i, (km, price, per100) in enumerate(plan):
            mo += 1
            if mo > 12:
                y, mo = y + 1, 1
            for j, day in enumerate((3, 10, 17, 24)):
                add(day, km / 4, price, per100, full=not (i == 1 and j == 1), missed=(i == 3 and j == 0))


def evaluate_recording(store: Store, session: int, rules: list[Rule]) -> dict:
    """Run rules over a stored session without writing anything."""
    s = store.one("SELECT * FROM sessions WHERE n=?", session)
    if s is None:
        raise KeyError(f"no session {session}")
    engine = RuleEngine(rules, build_context(store, s["vehicle_id"], s["capabilities"] or {}, session))
    stream = [(r["t"], 0, r["signal"], r["value"]) for r in store.rows(
        "SELECT t, signal, value FROM samples WHERE session=? ORDER BY t", session) if r["signal"] in SIGNALS]
    stream += [(e["t"], 1, e["kind"], e["data"]) for e in store.rows(
        "SELECT t, kind, data FROM events WHERE session=? ORDER BY t", session)]
    stream.sort(key=lambda x: (x[0], x[1]))
    firings, next_tick = [], 1.0
    for t, is_event, name, payload in stream:
        while t >= next_tick:
            firings += engine.tick(next_tick)
            next_tick += 1
        engine.event(t, name, payload) if is_event else engine.sample(t, name, payload)
    firings += engine.tick(next_tick)
    return {"session": public_id("sessions", session), "skipped": engine.skipped, "firings": [
        {"rule": f.rule.id, "title": f.rule.title, "severity": f.rule.severity, "t": f.t, "confidence": f.confidence,
         "evidence": [e.statement for e in f.evidence]} for f in firings]}
