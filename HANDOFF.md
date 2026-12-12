# Handoff (2026-12-11)

The first session stopped at a usage limit. Branch: `main`.

## Works, tested against the simulator (61 tests, run locally on Windows)
- Read-only transport gate, J1850/ELM327 parsing, serial link, collector with bounded reconnects
- 29 synthetic scenarios through one pipeline: collector, SQLite, 42 rules, investigations, reports
- Healthy scenarios trigger no rule; every fault scenario triggers its expected rules (seed 7)
- Local API, with smoke tests for status, simulation, overview, codes and cross-site blocking

## Written but not properly tested
- MCP server: builds and lists 35 tools; no client has connected and no tool was called through it
- AI assistant: only the turned-off fallback is tested. The local model on port 8087 answered a model-list request;
  no question was sent to it. Port 8085 was not running
- WebSocket, exports, maintenance, retention, backup, Ghost Hunter and before/after endpoints
- Rules without a scenario: ELEC-001/005/006/008, COOL-004, IDLE-003, LOAD-001, TRANS-002, DTC-002, AIR-001
- Serial link: never used with any adapter. All hardware validation is pending

## Not started
- Dashboard (`apps/dashboard`), all 21 screens, Playwright tests, screenshots
- PowerShell scripts in `scripts/`, CI, issue templates, secret scanning, dependency audit
- Independent security review
- MASTER-CHECKLIST, ROADMAP, SECURITY, CONTRIBUTING, CHANGELOG, THIRD-PARTY-NOTICES, CLAUDE.md, AGENTS.md
- docs/RULES.md (rules.py refers to it), architecture decisions, SOURCES, KNOWN-LIMITATIONS, AGENT-FINDINGS
- `.mcp.json` example, `.claude/agents`, `.claude/skills`

## Known defects
- `ruff check src tests` reports 15 issues
- In the seeded history, "alternator" ties with "poor connection" (0.70 each): voltage dips pull the averages down
  far enough to trigger ELEC-007/001. Those rules should ignore windows that contain dips
- Mode $06 tests are shown raw, without Ford's names

## Decisions
- One Python package instead of eleven; Apache-2.0; no python-OBD (GPL, no allowlist hook)
- Mode $22 and the ISO 9141 modules (ABS, airbag, 4WD, junction box) are out of scope for this release

## Next
1. Fix the ELEC-007 false positive. 2. Build the dashboard on the existing API. 3. Scripts and CI.
4. Test MCP and the local model. 5. Security review. 6. Remaining documents.

Continuation prompt: "Read HANDOFF.md in RangerDanger and continue from Next, starting with item 1."
