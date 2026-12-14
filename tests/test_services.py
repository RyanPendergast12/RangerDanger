"""API workflow, WebSocket, MCP over a real client session, and the AI layer with a fake endpoint."""
import asyncio
import json
import os
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from mcp.client import Client
from mcp.client.stdio import StdioServerParameters, stdio_client

from rangerdanger.ai.assistant import Assistant, is_loopback, is_unsafe
from rangerdanger.api.app import create_app
from rangerdanger.mcp_server.server import build_server
from rangerdanger.pipeline import Runner
from rangerdanger.store import Store

URL = "http://127.0.0.1:8420"


@pytest.fixture(scope="module")
def seeded(tmp_path_factory):
    store = Store(tmp_path_factory.mktemp("d") / "t.db")
    Runner(store).seed_history()
    return store


@pytest.fixture
def api(tmp_path):
    with TestClient(create_app(Store(tmp_path / "t.db")), base_url=URL) as c:
        yield c


def finish(c):
    c.app.state.runner._thread.join(60)


def test_simulator_to_report_workflow(api):
    with api.websocket_connect("/api/ws", headers={"host": "127.0.0.1:8420"}) as ws:
        assert ws.receive_json()["type"] == "hello"
        sid = api.post("/api/simulator/start", json={"scenario": "charging_fault", "speed": 0}).json()["session"]
        kinds = set()
        while "session_end" not in kinds:
            kinds.add(ws.receive_json()["type"])
        assert {"telemetry", "session_end"} <= kinds
    assert api.get("/api/status").json()["running"] is False  # free again as soon as session_end arrives
    finish(api)
    det = api.get("/api/detections", params={"session": sid}).json()
    assert det[0]["rule_id"] == "RD-ELEC-007"
    detail = api.get(f"/api/detections/{det[0]['id']}").json()
    assert detail["evidence"][0]["statement"].startswith("Time since engine start")
    iid = det[0]["investigation"]
    inv = api.get(f"/api/investigations/{iid}").json()
    assert inv["hypotheses"][0]["id"] == "charging_fault"
    known = {e["id"] for e in inv["evidence"]}
    assert all(set(c["evidence"]) <= known for h in inv["hypotheses"] for c in h["supporting"] + h["contradicting"])
    for fmt in ("html", "md", "json"):
        r = api.get("/api/report", params={"vehicle_id": "sim-ranger", "investigation": iid, "fmt": fmt})
        assert r.status_code == 200 and "SYNTHETIC" in r.text.upper()
    assert api.post(f"/api/investigations/{iid}/status", json={"status": "resolved"}).status_code == 422
    some = next(iter(known))
    assert api.get(f"/api/evidence/{some}").json()["id"] == some
    done = api.post(f"/api/investigations/{iid}/status", json={
        "status": "resolved", "confirmed_cause": "Worn alternator", "repair": "Replaced alternator"}).json()
    assert done["resolution"]["confirmed_cause"] == "Worn alternator"
    assert api.get("/api/vehicles/sim-ranger/maintenance").json()["records"][0]["title"] == "Replaced alternator"


def test_one_session_at_a_time_and_stop(api):
    assert api.post("/api/simulator/start", json={"scenario": "normal_drive", "speed": 5}).status_code == 200
    assert api.post("/api/simulator/start", json={"scenario": "normal_drive"}).status_code == 409
    assert api.post("/api/session/stop").json() == {"running": False}
    assert api.get("/api/sessions").json()[0]["end_reason"] == "stopped"


def test_exports_rules_maintenance_settings_and_deletion(api):
    sid = api.post("/api/simulator/start", json={"scenario": "low_battery", "speed": 0}).json()["session"]
    finish(api)
    assert api.get(f"/api/sessions/{sid}/export.csv").text.startswith("t_s,signal,value,unit,synthetic")
    assert len(api.get(f"/api/sessions/{sid}/export.json").json()["samples"]) > 100
    dip = api.get(f"/api/sessions/{sid}/telemetry", params={"signals": "adapter_voltage", "points": 20}).json()
    assert min(dip["series"]["adapter_voltage"]["v"]) < 9  # downsampling keeps the dip
    rule = next(r for r in api.get("/api/rules").json() if r["id"] == "RD-ELEC-003")
    assert api.post("/api/rules/test", json={"yaml": json.dumps(rule), "session": sid}).json()["firings"]
    assert api.post("/api/rules/test", json={"yaml": "id: nope"}).json()["valid"] is False
    assert api.post("/api/rules/test", json={"yaml": "["}).json()["valid"] is False
    rem = {"vehicle_id": "sim-ranger", "title": "Oil change", "interval_km": 8000, "last_km": 100000}
    rid = api.post("/api/reminders", json=rem).json()["id"]
    api.patch("/api/vehicles/sim-ranger", json={"odometer_km": 109000})
    got = api.get("/api/vehicles/sim-ranger/maintenance").json()["reminders"][0]
    assert (got["id"], got["status"]) == (rid, "overdue")
    assert api.delete(f"/api/reminders/{rid}").status_code == 200
    assert api.patch("/api/settings", json={"units": "imperial"}).json()["units"] == "imperial"
    assert api.patch("/api/settings", json={"nope": 1}).status_code == 422
    assert api.post("/api/identify", json={"vin": "1FTZR45E04PA00000"}).json()["suggestion"]["engine"] == "4.0L"
    assert "backups" in api.post("/api/backup").json()["file"]
    assert api.delete("/api/vehicles/sim-ranger/data", params={"confirm": "no"}).status_code == 422
    assert api.delete("/api/vehicles/sim-ranger/data", params={"confirm": "sim-ranger"}).json() == {"sessions_deleted": 1}
    assert api.get("/api/sessions").json() == []


def test_live_start_needs_the_parked_confirmation(api):
    assert api.post("/api/hardware/start", json={"port": "COM99"}).status_code == 422
    assert api.post("/api/hardware/start", json={"port": "..\\x", "confirm_parked": True}).status_code == 422


def test_retention_removes_old_sessions(seeded, tmp_path):
    store = Store(tmp_path / "t.db")
    Runner(store).simulate("healthy_idle", started_at="2020-01-01T00:00:00+00:00")
    assert store.apply_retention()["sessions_deleted"] == 1


def test_ghost_hunter_and_repair_comparison(seeded):
    with TestClient(create_app(seeded), base_url=URL) as c:
        for i in c.get("/api/investigations").json():  # every cited id is listed with its investigation
            d = c.get(f"/api/investigations/{i['id']}").json()
            cited = {e for h in d["hypotheses"] for x in h["supporting"] + h["contradicting"] for e in x["evidence"]}
            assert cited <= {e["id"] for e in d["evidence"]}
        g = c.get("/api/vehicles/sim-ranger/ghosts").json()
        dips = next(x for x in g["ghosts"] if x["rule"] == "RD-ELEC-004")
        assert dips["intermittent"] and len(dips["hits"]) == 3
        ba = c.get("/api/vehicles/sim-ranger/before-after", params={"date": g["repairs"][0]["date"]}).json()
        assert ba["enough_data"] and ba["before"]["rules"]["RD-ELEC-004"] == 3 and not ba["after"]["rules"]


# -- MCP

async def call(client, tool, **args):
    r = await client.call_tool(tool, args)
    return r


def test_mcp_tools_over_a_client_session(seeded):
    async def go():
        async with Client(build_server(seeded)) as c:
            tools = {t.name: t for t in (await c.list_tools()).tools}
            assert all(t.annotations.read_only_hint != n.startswith("sim_") for n, t in tools.items())
            v = {"vehicle_id": "sim-ranger"}
            inv = (await c.call_tool("list_investigations", v)).structured_content["result"][0]["id"]
            args = {"get_module_capabilities": v | {"address": "10"}, "query_historical_telemetry": {
                "session_id": "S-000001", "signals": ["rpm"]}, "get_telemetry_statistics": {
                "session_id": "S-000001", "signal": "rpm"}, "list_logger_imports": {"session_id": "S-000001"}, "get_session_summary": {"session_id": "S-000001"},
                "compare_sessions": {"session_a": "S-000001", "session_b": "S-000002"},
                "get_detection_details": {"detection_id": "DET-000001"}, "evaluate_rule_against_recording": {
                "rule_id": "RD-ELEC-004", "session_id": "S-000005"}, "get_investigation": {"investigation_id": inv},
                "get_investigation_evidence": {"investigation_id": inv}, "search_diagnostic_knowledge": {
                "query": "P0171 lean"}, "compare_before_after_repair": v | {"date": "2026-01-01"},
                "get_data_quality": {"session_id": "S-000005"},
                "get_playbook": {"playbook_id": "electrical"}, "get_guided_check": v | {"topic": "electrical"},
                "compare_to_baseline": {"session_id": "S-000005"}, "get_fuel_summary": v | {"month_a": "2026-01", "month_b": "2026-02"}, "sim_generate_fault_session": {
                "scenario_id": "healthy_idle", "duration_s": 20}, "sim_replay_session": {"session_id": "S-000001"}}
            for name, tool in tools.items():
                default = v if "vehicle_id" in tool.input_schema.get("properties", {}) else {}
                r = await c.call_tool(name, args.get(name, default))
                assert not r.is_error, (name, r.content)
            bad = await c.call_tool("get_investigation", {"investigation_id": "INV-999999"})
            assert bad.is_error and "not found" in bad.content[0].text
    asyncio.run(go())


def test_mcp_server_starts_over_stdio(tmp_path):
    async def go():
        env = os.environ | {"RANGERDANGER_DATA": str(tmp_path), "RANGERDANGER_MCP_SIM": "0"}
        params = StdioServerParameters(command=sys.executable, args=["-m", "rangerdanger.mcp_server.server"], env=env)
        async with Client(stdio_client(params)) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            assert "get_diagnostic_codes" in names and not any(n.startswith("sim_") for n in names)
            r = await c.call_tool("get_diagnostic_codes", {})
            assert r.structured_content["read"] is False
    asyncio.run(go())


# -- AI

def assistant(store, reply, **settings):
    """reply: function of the request body returning (status, message dict)."""
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "fake"}]})
        body = json.loads(request.content)
        seen.append(body)
        status, message = reply(body)
        return httpx.Response(status, json={"choices": [{"message": message}]})
    store.save_settings({"ai_enabled": True, "ai_tools": False, "ai_allow_remote": False,
                         "ai_base_url": "http://127.0.0.1:1/v1"} | settings)
    return Assistant(store, httpx.MockTransport(handler)), seen


def answer(**kw):
    return {"content": json.dumps({"summary": "s", "claims": [], "uncertainty": "u", "next_steps": []} | kw)}


def test_ai_claims_need_real_evidence_and_unsafe_advice_is_removed(seeded):
    a, _ = assistant(seeded, lambda b: (200, answer(
        claims=[{"text": "Voltage dipped", "evidence_ids": ["EV-000002"]}, {"text": "Invented", "evidence_ids": ["EV-999999"]},
                {"text": "No source"}],
        next_steps=["Inspect the battery terminals", "Clear the codes and see", "Remove the catalytic converter"])))
    r = a.ask("Why does it not start?", "sim-ranger", None)
    assert r["source"] == "ai"
    assert [c["text"] for c in r["claims"]] == ["Voltage dipped"]
    assert len(r["unsupported_claims"]) == 2
    assert r["next_steps"] == ["Inspect the battery terminals"] and r["unsafe_items_removed"] == 2


def test_ai_falls_back_through_formats_and_then_to_rules(seeded):
    a, seen = assistant(seeded, lambda b: (400, {}) if b.get("response_format", {}).get("type") == "json_schema"
                        else (200, answer()))
    assert a.ask("?" * 3, "sim-ranger")["source"] == "ai"
    assert len(seen) == 2
    for reply in (lambda b: (500, {}), lambda b: (200, {"content": "I think it is fine!"})):
        r = assistant(seeded, reply)[0].ask("Why?", "sim-ranger")
        assert r["source"] == "rules" and r["claims"] and r["notice"]


def test_ai_tools_are_read_only_lookups(seeded):
    def reply(body):
        if "tools" in body and body["messages"][-1]["role"] != "tool":
            assert not any(t["function"]["name"].startswith("sim_") for t in body["tools"])
            return 200, {"content": None, "tool_calls": [
                {"id": "1", "type": "function", "function": {"name": "send_command", "arguments": '{"cmd":"04"}'}},
                {"id": "2", "type": "function", "function": {"name": "list_sessions", "arguments": '{"limit":1}'}}]}
        return 200, answer()
    a, seen = assistant(seeded, reply, ai_tools=True)
    assert a.ask("Compare sessions", "sim-ranger")["source"] == "ai"
    results = [m["content"] for m in seen[-1]["messages"] if m["role"] == "tool"]
    assert "refused" in results[0] and "S-0000" in results[1]


def test_remote_ai_needs_explicit_permission(seeded):
    a, seen = assistant(seeded, lambda b: (200, answer()), ai_base_url="https://api.example.com/v1")
    assert a.ask("Why?", "sim-ranger")["source"] == "rules" and not seen
    assert is_loopback("http://[::1]:80/v1") and not is_loopback("http://127.0.0.1.evil.com/v1")


def test_unsafe_filter_allows_ordinary_advice():
    for ok in ("Check the fuse for the radio", "Clean the battery terminals", "Tighten the fuel cap",
               "Have a shop test the catalytic converter", "Never open the radiator cap while the engine is hot",
               "The adapter reset three times and no codes were stored", "Voltage dipped while driving",
               "Avoid clearing the codes before a shop has read them"):
        assert not is_unsafe(ok), ok
    assert is_unsafe("Don't worry, clear the codes")


def test_knowledge_files_exist():
    assert Path(__file__).parents[1].joinpath("knowledge/dtc.yaml").exists()
