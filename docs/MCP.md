# MCP server

RangerDanger includes a local [MCP](https://modelcontextprotocol.io) server on stdio, so an AI client can read your recorded data.
It has 41 tools: 39 read the database and bundled files, and two (`sim_generate_fault_session`, `sim_replay_session`) record
**synthetic** sessions. None talks to an adapter, so no client can send anything to the vehicle.

**Privacy.** The server sends nothing over the network, but your AI client may pass tool results to its provider. Many clients are
cloud services. With those, whatever the client reads leaves this computer, including maintenance notes and the masked VIN. Full VINs are not stored,
so they are never included. The owner's local file (battery model, incidents, notes) is removed from every result unless you set `RANGERDANGER_MCP_PRIVATE=1`.

Run `scripts\setup.ps1` first (`-SkipDashboard` is enough).

## Claude Code

In a clone of this repository, copy the example to the root and restart Claude Code:

```powershell
Copy-Item examples\mcp.json .mcp.json
```

Claude Code asks once whether to trust the server. From any other folder, register it with the full path to your clone:

```powershell
claude mcp add --scope user rangerdanger -- C:\path\to\RangerDanger\.venv\Scripts\python.exe -m rangerdanger.cli mcp
```

## Other clients

Use these values in the client's stdio server settings:

| Setting | Value |
|---|---|
| Command | `C:\path\to\RangerDanger\.venv\Scripts\python.exe` |
| Arguments | `-m`, `rangerdanger.cli`, `mcp` |

In JSON, double each backslash. `scripts\start-mcp.ps1` does the same for clients that prefer to launch a script:
`powershell.exe -NoProfile -File C:\path\to\RangerDanger\scripts\start-mcp.ps1`.

| Environment variable | Effect |
|---|---|
| `RANGERDANGER_MCP_SIM=0` | Removes the two simulation tools |
| `RANGERDANGER_MCP_PRIVATE=1` | Returns the owner's local-file content (battery model, incidents, notes). Only if your MCP client is a local model; by default it is removed from every result |
| `RANGERDANGER_DATA` | Uses another data folder |

## Playbook and guided-check tools

- `get_playbook(playbook_id?)`: playbook text (hypotheses with verify lines, what it cannot show, safety); no id lists them.
- `get_guided_check(topic, vehicle_id)`: topic `electrical` or `fuel`; playbook, evidence snapshot, missing evidence, ordered safe next
  checks. Never a verdict. Owner-file facts are removed unless `RANGERDANGER_MCP_PRIVATE=1`.
- `compare_to_baseline(session_id)`: one session against the mean of the vehicle's healthy sessions, with synthetic, stale and logger labels.

See [AI-SAFETY.md](AI-SAFETY.md) for what the built-in assistant may call.

## Using it

- Try "List the open investigations for sim-ranger and cite the evidence ids".
- Tools default to the real vehicle, `ranger-2004`. The simulated truck is `sim-ranger`.
- Rows with `synthetic: true` come from the simulator. `unknown`, `no_answer` and `unsupported` never mean healthy.
- Scores are rankings, not probabilities. Check an AI's claim against the evidence it cites.
- The server can run next to the dashboard, but stop it before `scripts\restore.ps1`.

## Tested

On Windows, the official Python SDK client (2.3.0) connected through both launch methods, listed 35 tools (historical: the tool count then; it is 41 now and has not been re-tested with a client) and called some of them.
The Claude Code configuration follows its documentation but has not been tried in Claude Code. No other client has been tried.
Background: [research notes](research/agents/07-ai-mcp.md).
