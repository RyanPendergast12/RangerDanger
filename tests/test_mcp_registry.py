"""The MCP tool list matches what the docs promise."""
import asyncio
from pathlib import Path

from rangerdanger.mcp_server.server import build_server
from rangerdanger.store import Store

NEW = {"get_playbook", "get_guided_check", "compare_to_baseline", "get_fuel_summary", "get_vehicle_record"}


def test_new_tools_are_registered_and_the_count_matches_the_docs(tmp_path):
    store = Store(tmp_path / "t.db")
    tools = asyncio.run(build_server(store).list_tools())
    names = {t.name for t in tools}
    assert NEW <= names
    assert len(tools) == 41 == len(names)
    sim = {n for n in names if n.startswith("sim_")}
    assert len(sim) == 2 and len(names - sim) == 39
    assert "It has 41 tools: 39 read" in Path(__file__).parents[1].joinpath("docs/MCP.md").read_text(encoding="utf-8")
    assert len(asyncio.run(build_server(store, simulation=False).list_tools())) == 39
