"""The owner's local file stays on this computer unless the MCP server is started in private mode."""
import asyncio

import pytest
from mcp.client import Client

from rangerdanger import vehicle_record
from rangerdanger.mcp_server.server import build_server
from rangerdanger.store import Store, now_iso
from rangerdanger.tools import scrub_owner

SECRETS = ("SECRETBAT", "SECRETINC", "SECRETNOTE")


@pytest.fixture
def store(tmp_path, monkeypatch):
    overlay = tmp_path / "ranger.yaml"
    overlay.write_text("profile: ford/ranger-2004\nbattery: {model: SECRETBAT, rated_cca: 590, installed_date: 2024-01-01, "
                       "health: good}\nincident_log: [{date: 2024-02-02, summary: SECRETINC}]\nnotes: [SECRETNOTE]\n",
                       encoding="utf-8")
    monkeypatch.setattr(vehicle_record, "overlay_path", lambda: overlay)
    s = Store(tmp_path / "t.db")
    s.insert("investigations", vehicle_id="ranger-2004", category="electrical", title="t", rule_id="RD-ELEC-003",
             severity="high", confidence=0.5, status="open", created_at=now_iso(), updated_at=now_iso())
    return s


def _keys(node):
    if isinstance(node, dict):
        return set(node) | set().union(*(_keys(v) for v in node.values()))
    return set().union(*(_keys(v) for v in node)) if isinstance(node, list) else set()


def call_all(store):
    async def go():
        out = {}
        keys = out.setdefault("_keys", set())
        async with Client(build_server(store)) as c:
            for name, args in (("get_vehicle_record", {"vehicle_id": "ranger-2004"}),
                               ("get_investigation", {"investigation_id": "INV-000001"}),
                               ("get_guided_check", {"topic": "electrical", "vehicle_id": "ranger-2004"})):
                r = await c.call_tool(name, args)
                assert not r.is_error, (name, r.content)
                out[name] = str(r.content) + str(r.structured_content)
                keys.update(_keys(r.structured_content))
        return out
    return asyncio.run(go())


def test_default_mcp_results_carry_no_owner_file_content(store, monkeypatch):
    monkeypatch.delenv("RANGERDANGER_MCP_PRIVATE", raising=False)
    got = call_all(store)
    assert not {"owner_context", "owner_reported", "owner_reported_label"} & got.pop("_keys")
    for name, text in got.items():
        assert not [s for s in SECRETS if s in text], name
        assert "owner:battery" not in text, name


def test_private_mode_is_an_explicit_opt_in(store, monkeypatch):
    monkeypatch.setenv("RANGERDANGER_MCP_PRIVATE", "1")
    got = call_all(store)
    assert "SECRETBAT" in got["get_vehicle_record"] and "SECRETBAT" in got["get_investigation"]
    assert "SECRETBAT" in got["get_guided_check"]


def test_the_dashboard_api_is_unchanged(store):
    from rangerdanger.queries import Queries
    assert "SECRETBAT" in str(Queries(store).vehicle_record("ranger-2004"))  # local path keeps it


def test_scrub_handles_hostile_nesting():
    deep = {"a": [({"key": "owner:note:0", "value": "X"}, {"key": "measured:pids", "value": 1},
                   [{"key": "owner:x"}, {"owner_context": 1, "ok": 2}])], "owner_reported": {"x": 1},
            "b": {"c": [{"key": 5}, {"key": None}, "owner:text", {"owner_reported_label": "y", "keep": True}]}}
    out = scrub_owner(deep)
    assert out == {"a": [[{"key": "measured:pids", "value": 1}, [{"ok": 2}]]],
                   "b": {"c": [{"key": 5}, {"key": None}, "owner:text", {"keep": True}]}}
    cyc: dict = {}
    for _ in range(100):
        cyc = {"n": cyc}
    scrub_owner(cyc)  # very deep input ends instead of recursing without limit
