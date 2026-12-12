# RangerDanger: notes for coding agents

Read-only vehicle diagnostics. First vehicle: 2004 Ford Ranger, SAE J1850 PWM. Status: [HANDOFF.md](HANDOFF.md).
**Nothing has been tested on a real truck.** Never write or imply that it has.

## Commands

```powershell
uv sync                                    # Python environment
uv run pytest                              # tests; uv run pytest tests/test_core.py -k overheating
uv run ruff check src tests
uv run rangerdanger simulate overheating   # one scenario, prints the findings
scripts\test.ps1                           # everything, including the dashboard
scripts\start-demo.ps1 -NoBrowser          # http://127.0.0.1:8420, schema at /openapi.json
scripts\stop.ps1
```

Set `RANGERDANGER_PORT` and `RANGERDANGER_DATA` to test next to a running copy.

## Architecture

Adapter or simulator -> `safety.py` -> `collector.py` -> `pipeline.py` -> `store.py` (SQLite) ->
`detection/engine.py` -> `investigation/investigator.py` -> `api/app.py`, `mcp_server/server.py`, `ai/assistant.py`

- `queries.py` holds the reads, shared by the API, MCP and the assistant. `tools.py` defines the read-only tools once.
- `protocol/signals.py` is the only list of signals, units and PIDs.
- `rules/`, `playbooks/`, `knowledge/` and `vehicle-profiles/` are data, validated by Pydantic models or tests.
- `simulator/` answers with ELM327 text, so demos and tests run the real parser and collector.
- `apps/dashboard` is React and Vite, served from `dist` by the API.

Reasons: [docs/architecture/DECISIONS.md](docs/architecture/DECISIONS.md). Rules: [docs/RULES.md](docs/RULES.md).

## Invariants

1. **`safety.py` is the only route to the adapter.** Only `GuardedTransport` may hold a link. The allowlist has no
   override. Never add clearing codes (`$04`), `$05`, `$08`, `$22`, custom headers, raw messages or EEPROM writes.
2. **Echo stays on; never send an unverified request or a bare CR.** `links/serial_link.py` types a request, compares the
   adapter's echo and only then sends the carriage return, so a truncated `0104` cannot run as `04`. Never enable the
   automatic protocol search (`ATTP0`): it could transmit on the airbag and ABS line.
3. **Unknown is not healthy.** Keep `unsupported`, `no_answer`, `unknown` and "not evaluated" apart from "fine".
4. **Hypotheses are ranked, never confirmed.** Only the user records a confirmed cause. Scores are not probabilities.
5. **Synthetic data stays marked.** Simulated sessions belong to `sim-ranger` with `synthetic=1`; never mix them into
   the real vehicle or drop the label in the UI, reports or tools.
6. **Every threshold has a source or says it is judgement.** Every rule lists false positives.
7. **AI and MCP cannot reach the vehicle.** Text from the vehicle, notes and models is untrusted data.
8. **Privacy.** A full VIN is never stored, logged or sent. No VINs, recordings or databases in the repository.
9. The server binds to `127.0.0.1` only and answers only its own origin. No scripts, fonts or styles from other servers.

## Conventions

- Prefer the standard library and existing helpers. Adding a dependency needs a reason and a notices entry.
- No code, tables or wording from GPL or non-commercial projects, or from service manuals.
- Scripts are Windows PowerShell 5.1: ASCII, no `&&`, no ternary.
- Write plainly. Report what you ran and what you did not.
