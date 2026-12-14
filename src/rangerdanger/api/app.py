"""Local HTTP and WebSocket API. Binds to 127.0.0.1 and refuses cross-site callers."""
from __future__ import annotations

import asyncio
import csv
import io
import json
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field, ValidationError
from yaml import YAMLError

from .. import __version__, config, fuel, reports, wizard
from ..ai.assistant import Assistant
from ..detection.rules import load_sources, parse_rule
from ..identify import identify
from ..investigation.investigator import Investigator
from ..pipeline import Runner, evaluate_recording
from ..protocol.signals import SIGNALS
from ..queries import Queries
from ..safety import LinkError
from ..simulator.scenarios import SCENARIOS
from ..store import SIM_VEHICLE, Store, now_iso, parse_id, public_id

LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MAX_BODY = 1_000_000
Day = Annotated[str, AfterValidator(lambda v: date.fromisoformat(v).isoformat())]  # a real calendar date
Limit = Annotated[int, Query(ge=1, le=1000)]


class SimStart(BaseModel):
    scenario: str
    seed: int = Field(1, ge=0, le=10**9)
    speed: float = Field(1, ge=0, le=60)
    duration_s: float | None = Field(None, ge=10, le=3600)


class LiveStart(BaseModel):
    port: str = Field(pattern=r"^(COM\d{1,3}|/dev/[A-Za-z0-9._-]+)$")
    baud: Literal[9600, 38400, 115200, 230400] | None = None
    confirm_parked: Literal[True]  # the user must state the vehicle is parked


class StatusChange(BaseModel):
    status: Literal["open", "monitoring", "resolved", "dismissed"]
    confirmed_cause: str | None = Field(None, max_length=500)
    repair: str | None = Field(None, max_length=200)
    outcome: str | None = Field(None, max_length=1000)
    date: Day | None = None


class RuleTest(BaseModel):
    yaml: str = Field(max_length=20000)
    session: str | None = None


class MaintenanceIn(BaseModel):
    vehicle_id: str
    date: Day
    kind: Literal["repair", "service", "inspection", "note"]
    title: str = Field(min_length=1, max_length=200)
    odometer_km: float | None = Field(None, ge=0, le=3e6)
    cost: float | None = Field(None, ge=0, le=1e7)
    receipt_ref: str | None = Field(None, max_length=200)
    notes: str | None = Field(None, max_length=4000)


class FillupIn(BaseModel):
    vehicle_id: str
    date: Day
    odometer_km: float = Field(ge=0, le=3e6)
    volume_l: float = Field(gt=0, le=fuel.MAX_VOLUME_L)
    total_cost: float | None = Field(None, gt=0, le=1e5)
    full_tank: bool = True
    missed_before: bool = False
    fuel_grade: str | None = Field(None, max_length=fuel.GRADE_CAP)
    note: str | None = Field(None, max_length=fuel.NOTE_CAP)


class ReminderIn(BaseModel):
    vehicle_id: str
    title: str = Field(min_length=1, max_length=200)
    interval_km: float | None = Field(None, gt=0, le=1e6)
    interval_days: int | None = Field(None, gt=0, le=36500)
    last_km: float | None = Field(None, ge=0, le=3e6)
    last_date: Day | None = None
    source: str | None = Field(None, max_length=300)


class VehicleChange(BaseModel):
    engine: Literal["unconfirmed", "2.3L", "3.0L", "4.0L"] | None = None
    odometer_km: float | None = Field(None, ge=0, le=3e6)


class VinIn(BaseModel):
    vin: str = Field(max_length=40)


class SettingsChange(BaseModel, extra="forbid"):
    ai_enabled: bool | None = None
    ai_base_url: str | None = Field(None, pattern=r"^https?://\S+$", max_length=300)
    ai_model: str | None = Field(None, max_length=200)
    ai_allow_remote: bool | None = None
    ai_tools: bool | None = None
    ai_context_chars: int | None = Field(None, ge=2000, le=200000)
    ai_timeout_s: int | None = Field(None, ge=5, le=900)
    retention_days: int | None = Field(None, ge=1, le=3650)
    raw_frame_retention_days: int | None = Field(None, ge=0, le=3650)
    units: Literal["metric", "imperial"] | None = None
    min_request_interval_ms: int | None = Field(None, ge=20, le=5000)


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    vehicle_id: str
    investigation: str | None = None


class Hub:
    """Fans collector messages out to WebSocket clients. Slow clients lose messages, not the collector."""

    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[asyncio.Queue] = set()

    def publish(self, message: dict) -> None:  # called from the collector thread
        if self.loop and self.clients:
            self.loop.call_soon_threadsafe(self._fan, message)

    def _fan(self, message: dict) -> None:
        for q in self.clients:
            if q.full():
                q.get_nowait()
            q.put_nowait(message)


def create_app(store: Store | None = None) -> FastAPI:
    store = store or Store(config.db_path())
    hub = Hub()
    runner = Runner(store, hub.publish)
    q, ai, investigator = Queries(store), Assistant(store), Investigator(store)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        hub.loop = asyncio.get_running_loop()
        store.apply_retention()
        yield
        await asyncio.to_thread(runner.stop)

    app = FastAPI(title="RangerDanger", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.runner = runner

    def local(headers) -> bool:
        """Stops DNS rebinding and other websites from driving the local API."""
        host = headers.get("host") or ""
        if host.rsplit(":", 1)[0] not in LOCAL_HOSTS:
            return False
        origin = headers.get("origin")
        # "same-site" covers other ports on this computer, which are not our pages either.
        return origin in (None, f"http://{host}") and headers.get("sec-fetch-site", "none") in ("none", "same-origin")

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if not local(request.headers):
            return JSONResponse({"detail": "RangerDanger only answers requests from this computer"}, 403)
        size = request.headers.get("content-length", "0")
        if "transfer-encoding" in request.headers or not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "the request is too large"}, 413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            f"connect-src 'self' ws://127.0.0.1:{config.PORT} ws://localhost:{config.PORT}; frame-ancestors 'none'")
        return response

    @app.exception_handler(KeyError)
    async def missing(_: Request, exc: KeyError):
        return JSONResponse({"detail": str(exc).strip("'\"")}, 404)

    @app.exception_handler(ValueError)
    async def invalid(_: Request, exc: ValueError):
        return JSONResponse({"detail": str(exc)}, 422)

    # -- status and vehicles
    @app.get("/api/status")
    def status():
        s = runner.session
        live = runner.running
        adapter = None
        if s and live:  # identity as recorded for the running session (None until the connection is made)
            row = store.one("SELECT capabilities FROM sessions WHERE n=?", s.n)
            ad = ((row or {}).get("capabilities") or {}).get("adapter") or {}
            adapter = {k: ad.get(k) for k in ("profile_id", "profile_name", "identity_confidence", "banner",
                                              "firmware", "cautions", "simulated", "atrv_v")} if ad else None
        return {"version": __version__, "running": live, "session": s.id if s and live else None,
                "synthetic": s.synthetic if s and live else None, "vehicle_id": s.vehicle_id if s and live else None,
                "adapter": adapter, "rules_loaded": len(runner.rules), "read_only": True}

    @app.get("/api/vehicles")
    def vehicles():
        return q.vehicles()

    @app.get("/api/vehicles/{vid}")
    def vehicle(vid: str):
        return q.vehicle(vid)

    @app.patch("/api/vehicles/{vid}")
    def change_vehicle(vid: str, body: VehicleChange):
        q.vehicle(vid)
        if cols := body.model_dump(exclude_none=True):
            store.update("vehicles", vid, key="id", **cols)
        return q.vehicle(vid)

    @app.get("/api/vehicles/{vid}/record")
    def vehicle_record(vid: str):
        return q.vehicle_record(vid)

    @app.get("/api/wizard")
    def connection_wizard(vehicle_id: str | None = None):
        from ..links.serial_link import discover
        live = runner.session.vehicle_id if runner.running and runner.session else None
        return wizard.build(q, discover(), runner.running, vehicle_id or live)

    @app.get("/api/vehicles/{vid}/overview")
    def overview(vid: str):
        invs = q.investigations(vid)
        return {"vehicle": q.vehicle(vid), "latest": q.latest(vid), "sessions": q.sessions(vid, 8),
                "investigations": [i for i in invs if i["status"] in ("open", "monitoring")],
                "detections": q.detections(vid, limit=12), "codes": q.codes(vid), "readiness": q.readiness(vid)}

    for name, fn in {"capabilities": q.capabilities, "latest": q.latest, "codes": q.codes, "trends": q.trends,
                     "freeze-frame": q.freeze_frame, "readiness": q.readiness, "ghosts": q.ghosts,
                     "maintenance": q.maintenance}.items():
        app.get(f"/api/vehicles/{{vehicle_id}}/{name}", name=name)(fn)

    @app.get("/api/playbooks")
    def playbooks():
        return q.playbooks()

    @app.get("/api/playbooks/{pid}")
    def playbook(pid: str):
        return q.playbook(pid)

    @app.get("/api/vehicles/{vid}/guided/{topic}")
    def guided(vid: str, topic: Literal["electrical", "fuel"]):
        return q.guided_check(vid, topic)

    @app.get("/api/vehicles/{vid}/before-after")
    def before_after(vid: str, date: Day):
        return q.before_after(vid, date)

    @app.delete("/api/vehicles/{vid}/data")
    def wipe(vid: str, confirm: str):
        if confirm != vid:
            raise HTTPException(422, "confirm must repeat the vehicle id")
        if runner.running:
            raise HTTPException(409, "stop the running session first")
        q.vehicle(vid)
        return {"sessions_deleted": store.delete_all_data(vid)}

    @app.post("/api/identify")
    def identify_vin(body: VinIn):
        return identify(body.vin)

    # -- sessions
    @app.get("/api/signals")
    def signals():
        return [s.public() for s in SIGNALS.values()]

    @app.get("/api/sessions")
    def sessions(vehicle_id: str | None = None, limit: Limit = 50):
        return q.sessions(vehicle_id, limit)

    @app.get("/api/sessions/compare")
    def compare(a: str, b: str):
        return q.compare(a, b)

    @app.get("/api/sessions/{sid}")
    def session(sid: str):
        return q.session(sid)

    @app.delete("/api/sessions/{sid}")
    def delete_session(sid: str):
        n = parse_id("sessions", sid)
        if runner.running and runner.session.n == n:
            raise HTTPException(409, "this session is still recording")
        q.session(sid)
        store.delete_session(n)
        return {"deleted": sid}

    @app.get("/api/sessions/{sid}/telemetry")
    def telemetry(sid: str, signals: str, start: float = -1e9, end: float = 1e9,
                  points: Annotated[int, Query(ge=10, le=20000)] = 800):
        return q.telemetry(sid, [s for s in signals.split(",") if s][:32], start, end, points)

    @app.get("/api/sessions/{sid}/imports")
    def imports(sid: str):
        return q.imports(sid)

    @app.get("/api/sessions/{sid}/quality")
    def quality(sid: str):
        return q.data_quality(sid)

    @app.get("/api/sessions/{sid}/frames")
    def frames(sid: str, limit: Annotated[int, Query(ge=1, le=2000)] = 200, offset: Annotated[int, Query(ge=0)] = 0):
        return store.rows("SELECT t, request, response, latency_ms FROM frames WHERE session=? ORDER BY t "
                          "LIMIT ? OFFSET ?", parse_id("sessions", sid), limit, offset)

    @app.get("/api/sessions/{sid}/export.{fmt}")
    def export(sid: str, fmt: Literal["csv", "json"]):
        s = q.session(sid)
        rows = store.rows("SELECT t, signal, value FROM samples WHERE session=? ORDER BY t", parse_id("sessions", sid))
        head = {"Content-Disposition": f'attachment; filename="{sid}.{fmt}"'}
        if fmt == "json":
            return Response(json.dumps({"session": s, "samples": rows, "logger_imports": q.imports(sid)}), media_type="application/json", headers=head)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["t_s", "signal", "value", "unit", "synthetic"])
        w.writerows([r["t"], r["signal"], r["value"], SIGNALS[r["signal"]].unit, s["synthetic"]] for r in rows)
        return Response(buf.getvalue(), media_type="text/csv", headers=head)

    # -- recording
    @app.get("/api/simulator/scenarios")
    def scenarios():
        return q.scenarios()

    @app.post("/api/simulator/start")
    def sim_start(body: SimStart):
        if body.scenario not in SCENARIOS:
            raise HTTPException(404, f"no scenario {body.scenario}")
        try:
            return {"session": runner.simulate(body.scenario, body.seed, body.speed, body.duration_s, background=True).id}
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/api/simulator/seed-history")
    def seed_history():
        if runner.running:
            raise HTTPException(409, "stop the running session first")
        if store.one("SELECT n FROM sessions WHERE vehicle_id=? LIMIT 1", SIM_VEHICLE):
            raise HTTPException(409, "the simulated vehicle already has sessions; delete its data first")
        return {"sessions": runner.seed_history()}

    @app.get("/api/hardware/ports")
    def ports():
        from ..links.serial_link import discover
        return discover()

    @app.post("/api/hardware/start")
    def live_start(body: LiveStart):
        try:
            session = runner.live(body.port, body.baud)
            store.event(session.n, 0.0, "parked_confirmed", {})  # the request cannot get here without confirm_parked
            return {"session": session.id}
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from exc
        except LinkError as exc:
            raise HTTPException(502, str(exc)) from exc

    @app.post("/api/session/stop")
    def stop():
        runner.stop()
        return {"running": runner.running}

    # -- detections, rules, investigations
    @app.get("/api/detections")
    def detections(vehicle_id: str | None = None, session: str | None = None, status: str | None = None,
                   limit: Limit = 200):
        return q.detections(vehicle_id, session, status, limit)

    @app.get("/api/detections/{did}")
    def detection(did: str):
        return q.detection(did)

    @app.post("/api/detections/{did}/status")
    def detection_status(did: str, status: Literal["open", "acknowledged", "false_positive"]):
        q.detection(did)
        store.update("detections", parse_id("detections", did), status=status)
        return q.detection(did)

    @app.get("/api/evidence/{eid}")
    def evidence(eid: str):
        return q.evidence(eid)

    @app.get("/api/rule-sources")
    def rule_sources():
        return load_sources(config.RULES_DIR)

    @app.get("/api/rules")
    def rules():
        return q.rules()

    @app.post("/api/rules/test")
    def test_rule(body: RuleTest):
        try:
            rule = parse_rule(body.yaml)
        except (ValidationError, YAMLError, TypeError) as exc:
            return {"valid": False, "errors": [f"{'.'.join(map(str, e['loc'])) or 'rule'}: {e['msg']}" for e in
                                               exc.errors()] if isinstance(exc, ValidationError) else [str(exc)]}
        if any(p.recurrence for p in rule.condition.leaves()):
            return {"valid": True, "note": "Recurrence rules need the full rule set, so only the format was checked."}
        rule = rule.model_copy(update={"suppressed_by": []})
        out = {"valid": True, "rule": rule.id}
        return out | (evaluate_recording(store, parse_id("sessions", body.session), [rule]) if body.session else {})

    @app.get("/api/investigations")
    def investigations(vehicle_id: str | None = None, status: str | None = None):
        return q.investigations(vehicle_id, status)

    @app.get("/api/investigations/{iid}")
    def investigation(iid: str):
        return q.investigation(iid)

    @app.post("/api/investigations/{iid}/status")
    def investigation_status(iid: str, body: StatusChange):
        res = body.model_dump(exclude={"status"}, exclude_none=True) or None
        investigator.set_status(parse_id("investigations", iid), body.status, res)
        return q.investigation(iid)

    # -- maintenance
    @app.post("/api/maintenance")
    def add_maintenance(body: MaintenanceIn):
        q.vehicle(body.vehicle_id)
        return {"id": public_id("maintenance", store.insert("maintenance", **body.model_dump()))}

    @app.post("/api/fillups")
    def add_fillup(body: FillupIn):
        n = fuel.record_fillup(store, **body.model_dump())
        rep = q.fuel(body.vehicle_id)
        row = next(f for f in rep["fills"] if f["id"] == public_id("fillups", n))
        return {"id": row["id"], "synthetic": row["synthetic"], "economy": row["economy"],
                "odometer_km": q.vehicle(body.vehicle_id)["odometer_km"]}

    @app.get("/api/vehicles/{vid}/fuel")
    def vehicle_fuel(vid: str, a: str | None = None, b: str | None = None):
        return q.fuel(vid, a, b)

    @app.post("/api/reminders")
    def add_reminder(body: ReminderIn):
        q.vehicle(body.vehicle_id)
        if not (body.interval_km or body.interval_days):
            raise HTTPException(422, "set a distance interval, a time interval, or both")
        return {"id": public_id("reminders", store.insert("reminders", **body.model_dump()))}

    @app.delete("/api/{table}/{ident}")
    def delete_entry(table: Literal["maintenance", "fillups", "reminders"], ident: str):
        if not store.run(f"DELETE FROM {table} WHERE n=?", parse_id(table, ident)).rowcount:
            raise HTTPException(404, f"{ident} not found")
        return {"deleted": ident}

    # -- reports, AI, settings
    @app.get("/api/report")
    def report(vehicle_id: str, investigation: str | None = None, session: str | None = None,
               fmt: Literal["json", "md", "html"] = "html", include_private: bool = False):
        r = reports.build(q, vehicle_id=vehicle_id, investigation=investigation, session=session,
                          include_private=include_private)
        if fmt == "json":
            return r
        return HTMLResponse(reports.html(r)) if fmt == "html" else PlainTextResponse(
            reports.markdown(r), media_type="text/markdown")

    @app.get("/api/ai/status")
    def ai_status():
        return ai.status()

    @app.post("/api/ai/ask")
    def ai_ask(body: Ask):
        return ai.ask(body.question, body.vehicle_id, body.investigation)

    @app.get("/api/knowledge")
    def knowledge(query: str, limit: Limit = 8):
        return q.search_knowledge(query, min(limit, 20))

    @app.get("/api/settings")
    def get_settings():
        return store.settings()

    @app.patch("/api/settings")
    def patch_settings(body: SettingsChange):
        return store.save_settings(body.model_dump(exclude_none=True))

    @app.post("/api/retention/apply")
    def retention():
        return store.apply_retention()

    @app.get("/api/audit")
    def audit(limit: Limit = 100):
        return store.rows("SELECT at, kind, detail FROM audit ORDER BY n DESC LIMIT ?", min(limit, 500))

    @app.post("/api/backup")
    def backup():
        folder = Path(store.path).parent / "backups"
        folder.mkdir(exist_ok=True)
        dest = folder / f"rangerdanger-{now_iso()[:19].replace(':', '')}.db"
        store.backup(dest)
        return {"file": str(dest)}

    # -- live stream
    @app.websocket("/api/ws")
    async def ws(sock: WebSocket):
        if not local(sock.headers):
            await sock.close(code=1008)
            return
        await sock.accept()
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        hub.clients.add(queue)

        async def send():
            while True:
                await sock.send_json(await queue.get())
        sender = asyncio.create_task(send())
        try:
            await sock.send_json({"type": "hello"} | status())
            while True:
                await sock.receive_text()  # clients only listen; this notices the disconnect
        except WebSocketDisconnect:
            pass
        finally:
            hub.clients.discard(queue)
            sender.cancel()

    # -- dashboard
    dist = config.DASHBOARD_DIST
    if (dist / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/", include_in_schema=False)  # the dashboard uses hash routes, so no other path is needed
        def index():
            return FileResponse(dist / "index.html")
    return app
