# AI and MCP safety

**Live local-model inference was NOT used while this was built or tested.** The local AI server (port 8087) was never called,
probed or restarted. Every test uses a fake endpoint (`httpx.MockTransport`), and `tests/conftest.py` makes any test fail loudly if
it tries to open a socket to port 8087.

## What the AI and MCP can read
The local database (sessions, samples, findings, investigations, maintenance, fuel log, logger import provenance) and the bundled
files (rules, playbooks, knowledge cards). The built-in assistant may request only the tools in `MODEL_TOOLS`
(`ai/assistant.py`): 13 read-only lookups, at most 4 per round, 3 rounds and 8 in total, with arguments under 2000 characters.

## What they can never do
Reach the adapter, the serial port or `GuardedTransport`; clear codes; start a live session; write the database. `ai/`,
`mcp_server/` and `tools.py` do not import `links` or `serial`. They reach `safety`, `collector` and `adapters` only through shared modules such as the pipeline, and no tool calls into them (checked by import scan and a subprocess test). The only MCP tools that write are
`sim_generate_fault_session` and `sim_replay_session`, which record synthetic sessions on `sim-ranger`; there are no local-note tools.

## Evidence labelling
Every claim must cite evidence ids that were supplied; others are listed under `unsupported_claims` as "no evidence yet". The model is
told, from the database, what is SYNTHETIC, which signals are stale, no_data or unsupported and why, the adapter quirks of the last
session, external logger recordings (a separate source, aligned or NOT ALIGNED, never used by rules), that OWNER-REPORTED facts are not
measurements, and that fuel expenditure is not economy. Knowledge cards carry their evidence class, source and limits; COMMUNITY-REPORTED
cards are "patterns to check, not diagnoses"; recall and bulletin cards say "check by VIN locally". Hypotheses are ranked, never
confirmed, and scores are not probabilities. Every answer carries `caution`, `diagnosis_note` and the playbook's fixed `safety` text.

## Unsafe advice filter
Model output is checked (`is_unsafe`) and removed when it advises clearing codes, bypassing or disabling emissions, airbag, battery or
safety interlocks, working under the hood with the engine running or cranking, buying or replacing parts as a sure fix, or claims a
confirmed cause. It is a safety net, not a guarantee. Text is first normalised (NFKC, invisible characters removed). A warning
such as "never" or "do not" exempts a match only when it is in the same clause, within 3 words before it, and is not itself
negated ("don't hesitate to clear the codes" is still caught). It is regex-based: spaced-out letters, paraphrases and advice it
has no pattern for can pass, so the playbook's fixed safety text is always shown beside an AI answer and the cited evidence must
be opened before acting.

## How injection is contained
Text from the adapter, device labels, fill-up notes, import file names, owner file, notes and knowledge cards is data. It is placed
inside `<data>` tags with `<` escaped, so it cannot close the tag, and it never reaches the system message. The tool executor
refuses unknown names, malformed calls and over-long arguments, so injected text cannot add a tool.

## Owner overlay
The owner's local file is sent to a model only when the AI address is loopback; tool results are scrubbed of it otherwise.
`GET /api/investigations/{id}`, `/api/vehicles/{id}/guided/electrical` and `?include_private=true` reports can contain it: the API binds to
127.0.0.1 and refuses other hosts and origins, so keep it that way.

**MCP removes it by default.** Every MCP tool result is scrubbed of the owner file (the `owner:*` items of the vehicle record,
`owner_context`, `owner_reported`), because a cloud client such as Claude Desktop or Claude Code passes tool results to a remote model.
Set `RANGERDANGER_MCP_PRIVATE=1` to restore them, only if your MCP client is a local model. Maintenance notes, fill-up notes and
logger file names are not part of the owner file and are still returned.

## Read-only enforcement
Read-only is proved by tests (a write-denying SQLite authorizer over every tool, import scans) and not enforced by a separate
read-only database connection. The MCP and assistant tools share the app's connection; a separate `mode=ro` connection was not added.

## Testing with mocks
`tests/test_ai_safety.py` (read-only proof with a write-denying SQLite authorizer, import checks, an obedient hostile fake model,
overlay rule, AI off by default, fallback), `test_ai_guided.py`, `test_ai_knowledge.py`, `test_ai_reports.py`. Build a fake model with
`httpx.MockTransport` and pass it to `Assistant(store, transport)`.
