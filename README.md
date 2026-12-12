# RangerDanger

Offline-first, strictly read-only automotive diagnostics with SIEM-style detection and investigation.
First vehicle: 2004 Ford Ranger Edge 4x4. **Early development: the backend works with a simulator, there is no
dashboard yet, and nothing has been tested on a real truck.**

```powershell
uv sync
uv run rangerdanger simulate intermittent_electrical   # record a synthetic fault and list its findings
uv run rangerdanger seed-history                       # two weeks of synthetic history
uv run rangerdanger serve --no-browser                 # API on http://127.0.0.1:8420/docs
uv run rangerdanger mcp                                # MCP server on stdio
uv run pytest
```

Requests to the vehicle pass one allowlist (`src/rangerdanger/safety.py`). Clearing codes, actuator tests, flashing
and custom messages cannot be sent. See [HANDOFF.md](HANDOFF.md) for status and
[the hardware guide](docs/HARDWARE-BUYING-GUIDE.md) for the adapter. Licence: Apache-2.0.
