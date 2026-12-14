# Handoff (2026-12-14)

Read [CLAUDE.md](CLAUDE.md) for commands, architecture and invariants, and [MASTER-CHECKLIST.md](MASTER-CHECKLIST.md)
for status per requirement. Numbering of phases follows [ROADMAP.md](ROADMAP.md).

## State
- **No hardware has been used. Nothing has been measured on the real truck.** Everything below is simulation, documents and tests.
- The adapter is a **Vgate vLinker FS USB**. It has been bought and shipped but has not arrived.
- Branch stack (nothing merged by this work): `main` <- PR #1 `feat/platform` (open) <- `feat/external-logger-import`
  (GitHub CI passed on 2026-12-14, run 49217036767, commit d8c1167) <- `feat/ranger-readiness` (this branch).
  Merge in that order. CI for this branch is reported in the final section.
- Phases 0 and 1 are done against the simulator. Phase 4 (external logger) is built with synthetic traces only.
  Phase 2 (first connection) is software-ready and waits for the adapter.

## Gating check when the adapter arrives (keep the return window open)
The research found that the vLinker FS USB probably speaks J1850 PWM (the firmware changelog has maintained PWM code; the
2.2.78 minimum is real and is about legacy PWM receive handling), but this was **not confirmed on a real bus**. The
connection wizard's protocol step is the check: it must show J1850 PWM (protocol 1) and the truck must answer at least one
reading. See [docs/research/VGATE-VLINKER-FS-USB.md](docs/research/VGATE-VLINKER-FS-USB.md).

## First session with the adapter
Follow [docs/FIRST-CONNECTION.md](docs/FIRST-CONNECTION.md) (written before the adapter arrived, never run on hardware).
Short form: parked and outdoors, key On and engine off, `scripts\doctor.ps1`, then `scripts\start-live.ps1 -Port COMx`
(it asks you to type PARKED), then read the Connection wizard at `#/connect`.

## What this branch added (2026-12-13 and 2026-12-14)
- **Adapter-quirk rehearsal**: a deterministic fake ELM327 with 50 named quirks, and hardening of the serial link and
  collector. SEARCHING, BUS INIT and automatic protocol end the session. Port contention and USB loss give plain messages.
  The echo of every request is verified (also for the ATZ probe) before its carriage return is sent. Details and the
  honest list of unverified assumptions: [docs/ADAPTER-QUIRKS.md](docs/ADAPTER-QUIRKS.md).
- **Vgate adapter profile**: identity from banner text, never from USB VID/PID alone. The firmware number is reported only
  if the allowlisted commands show it, otherwise the wizard says it is not readable (no `VT*`/`ST*` writes were added).
- **Vehicle record with a local overlay**: public profile plus an optional gitignored `data/vehicle-local/ranger.yaml`
  for owner-specific facts (battery, history). VIN-like strings are refused. Every field carries an evidence class.
- **Connection wizard** (15 read-only steps) in the API and the dashboard (`#/connect`), plus `#/vehicle` and `#/fuel`.
- **Staleness fix**: `latest()` no longer reads "valid" when every signal stopped at once.
- **Fuel log and spend analysis** (Problem B): fill-ups with full-tank economy, partial and missed fills, exact
  distance/price/economy decomposition. Expenditure alone is never presented as a diagnosis. See [docs/FUEL-TRACKING.md](docs/FUEL-TRACKING.md).
- **Differential playbooks** for the intermittent electrical problem (Problem A) and fuel expenditure; the external
  logger is a separate evidence source and never feeds a rule.
- **Research** with an evidence class on every claim: Ford 3.0L specs, recalls and EPA economy, diagnostics and
  thresholds, the Vgate adapter. Several repo values were corrected from it (see CHANGELOG).
- **AI and MCP**: read-only playbook, guided-check and knowledge tools, evidence classes in retrieval, a stricter advice
  filter, tool-call caps, an MCP owner-data scrub by default, and a test guard that fails any test touching port 8087.
  Live local-model inference was **not** used in this work: all AI tests use fakes. See [docs/AI-SAFETY.md](docs/AI-SAFETY.md).

## External logger import (Phase 4)
`rangerdanger logger import|list|realign|remove`, read-only `GET /api/sessions/{sid}/imports`, signal `logger_voltage`.
[docs/LOGGER-IMPORT.md](docs/LOGGER-IMPORT.md). No real PicoScope file has been seen: the format rules come from documents
and parser code ([docs/research/PICOSCOPE-CSV-FORMATS.md](docs/research/PICOSCOPE-CSV-FORMATS.md)). Share the first 3 header
lines and 5 data rows of one short real file to settle the open questions.

## Last test run (Windows 11, Python 3.12, 2026-12-14, branch `feat/ranger-readiness`)
`scripts\test.ps1 -EndToEnd`: ruff clean, 679 Python tests pass, type check and build pass, 28 of 28 browser tests pass.
The independent QA run earlier found one failing browser test (a duplicate "SYNTHETIC" text on the Reports screen, fixed
in the test locator) and a surviving mutant (the wizard could show "parked" as done; fixed with a test).

## Independent review
- Security review (a separate agent, launched with the model setting `opus`; the harness does not echo the model back, so
  treat that as requested, not proven): one blocker, six should-fix items. The blocker was that a stub left in the adapter
  line buffer plus a lost-echo ATZ probe could let a `04` (clear codes) run. All were fixed, each with a regression test that
  failed before the fix, and the original repro scripts were re-run on the fixed code: `04` no longer runs.
- QA review (a second agent): regression proof against the base commit, 21 mutants (20 caught, 1 survivor now fixed),
  independent recomputation of the fuel math, a hard-kill test.
- Residual risks the reviews could not close: the advice filter is regex-based (a net, not a guarantee); read-only access for
  AI/MCP tools is proved by tests, not enforced by a separate read-only database connection; VIN obfuscation by
  short groups with words in between can slip past the overlay check; an adapter whose echo was switched off by another tool
  cannot connect until it is power-cycled (by design); `SEARCHING` stops a session even on a harmless adapter (fails safe);
  all timings are simulated.
- Seeded demo ids shift when init requests change (INV-000002 became a different finding because two extra startup requests
  moved the simulator's sampling phase). Not a detection regression; tests now read titles from the API.

## Known gaps
- Every threshold is untested on a real truck, and several are engineering judgement (marked in each rule).
- Coolant: the old 111 C "overheat for every engine" value came from the 2.3L thermostat and does not apply to the 3.0L V6.
  No Ford overheat or fan-on temperature was found for the 3.0L. RD-COOL-001/002 keep their numbers but are now labelled judgement.
- The engine (3.0L Vulcan) and transmission code D (a 5R44E automatic per Ford's owner guide) are **owner-reported** from labels.
  Axle code R7 and paint E4 come from community tables only. None is measured.
- The instrument cluster network (CAN) is unconfirmed; only the PCM is read in this release.
- Mode $06 values are raw. ABS, airbag, 4WD and cluster modules are not read.
- The OBD port cannot show the cranking voltage dip. That needs the separate logger.
- Ford's Scheduled Maintenance Guide and a verified TSB list were not retrieved. Recall applicability can only be checked
  by VIN on Ford's or NHTSA's site (the software never stores the VIN).
- On Windows, Python prints harmless `ConnectionResetError` traces when a browser tab closes.
- Public docs contain factory-configuration codes from the owner's labels (axle/transmission/paint decode tables). The
  owner-specific values (engine and EVAP family codes, build month) were moved out; see the privacy note in the final report.

## Next
1. Merge PR #1, then review the logger branch, then this one. 2. Adapter arrives: run the first-connection guide and the
gating check. 3. Share the sanitized results. 4. Tune rules from real recordings.

**Next task that needs no hardware:** a sanitized "first connection report". One command that, after a session, prints a
copy-paste text block (adapter banner and profile match, protocol, supported readings, real request rate, adapter_quirk
events, firmware readable or not) with no VIN, no serials and no owner overlay, plus `logger sample FILE` that prints only
the first 3 header lines and 5 data rows of a PicoScope CSV for sharing. It turns the first hardware day into evidence the
next session can use immediately, and it keeps private data out of what you paste back. After that: a read-only database
connection for AI/MCP tools (closes the last "proved by tests, not enforced" gap).
