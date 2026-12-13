# Handoff (2026-12-13)

Read [CLAUDE.md](CLAUDE.md) for commands, architecture and invariants, and [MASTER-CHECKLIST.md](MASTER-CHECKLIST.md)
for status per requirement.

## State
- Phases 0 and 1 are done against the simulator. Phase 4 (external logger import) is built and tested with synthetic
  traces only, see below. Phases 2, 3 and 5 wait for hardware or are not started. Numbering follows ROADMAP.md.
- Pull request #1 (`feat/platform`) is open and not merged. The logger work is on `feat/external-logger-import`, which
  is stacked on `feat/platform`. Merge PR #1 first, then open a pull request for this branch. `git log` has the commits.
- **No hardware has been used.** The adapter has not been bought.

## Start
`scripts\setup.ps1`, then `scripts\start-demo.ps1`. Stop with `scripts\stop.ps1`. Tests: `scripts\test.ps1`.

## External logger import (Phase 4, 2026-12-13)
- `rangerdanger logger import|list|realign|remove`, a read-only `GET /api/sessions/{sid}/imports`, and the
  `logger_voltage` signal. Details: [docs/LOGGER-IMPORT.md](docs/LOGGER-IMPORT.md). There is no write route in the API,
  MCP or AI tools, and the importer has no path to the adapter.
- Logger rows live in their own tables, so rules, investigations and summaries cannot see them. No cranking rule or
  threshold was added.
- **No real PicoScope file has been seen.** The format rules come from documents and parser code, see
  [docs/research/PICOSCOPE-CSV-FORMATS.md](docs/research/PICOSCOPE-CSV-FORMATS.md) (verified and unverified claims are
  marked). The cheapest next step is for the owner to save one short PicoScope CSV and share only its first 3 header
  lines and 5 data rows.
- The dashboard plots it beside adapter and module voltage with a badge for synthetic and for not aligned. The
  simulator records no module voltage, so the three-line plot is proven only with mocked responses.
- Alignment is a manual offset. The logger clock is independent and drifts.
- An independent review found one blocker and six should-fix items. All were fixed with regression tests. Not covered
  by a test: killing the process mid-import (checked by hand once, the database stayed empty and consistent), a file
  locked by another Windows process, and backup of a very large database.

## Last test run (Windows 11, Python 3.12, 2026-12-13, branch `feat/external-logger-import`)
`scripts\test.ps1 -EndToEnd`: ruff clean, 289 Python tests pass, type check and build pass, 18 of 18 browser tests
pass. A 2,000,000-row import took about 7 to 9 s and a 20,000-point query about 1.4 s in the reviewer's runs. CI has
not run on this branch yet. The checks for PR #1 were run on 2026-12-12.

The local model (Qwen4-35B-A3B on port 8087, not 8085) answered one question in about 20 seconds. An earlier answer
cited real evidence for a false claim, so its context now includes dates and every answer carries a caution.

The local model (Qwen4-35B-A3B on port 8087, not 8085) answered one question in about 20 seconds. An earlier answer
cited real evidence for a false claim, so its context now includes dates and every answer carries a caution.

## Hardware recommendation
OBDLink EX (USB). Ask OBDLink about the known fault in some late-2026 units before ordering. Backup choice: OBDLink MX+.
Prices, links and the three configurations are in [docs/HARDWARE-BUYING-GUIDE.md](docs/HARDWARE-BUYING-GUIDE.md).

## First session with the adapter
1. Parked, outdoors, key ON, engine off: `scripts\doctor.ps1`, then `scripts\start-live.ps1 -Port COMx`.
2. Check that the echo check passes, which PIDs are supported, whether the VIN is returned, and the real request rate.
3. Compare the adapter voltage with a multimeter at the battery.
4. Turn the key off and confirm that the session ends by itself within about a minute.
5. Only then start the engine. Record three or more healthy sessions so that baseline rules can work.

## Known gaps
- Every threshold is untested on a real truck, and several are engineering judgement (marked in each rule)
- The coolant warning uses 111 C for every engine. Research suggests about 106 C for the V6s once the engine is confirmed
- The engine is unconfirmed. VIN position 8: E = 4.0L, U or V = 3.0L
- Mode $06 values are raw. ABS, airbag, 4WD and cluster modules are not read
- The OBD port cannot show the cranking voltage dip. That needs a separate logger, now importable but not yet tried with a real one
- On Windows, Python prints harmless `ConnectionResetError` traces when a browser tab closes

## Next
1. Merge PR #1, then review this branch. 2. Confirm the engine. 3. Buy and bench-check the adapter. 4. First truck session.
5. Tune rules from real recordings, then add more. 6. Package a release.

Next task that needs no hardware: an adapter-quirk rehearsal. Extend the fake adapter so it injects known ELM327
quirks (late or missing echo, `SEARCHING...`, `BUFFER FULL`, `CAN ERROR`, `LV RESET`, stray banners, slow replies, clone
adapters that lack J1850 PWM) and prove that the serial link, safety gate and collector fail safe, never send an
unverified request and never report "healthy" for missing data. The first truck session is the largest unproven risk
and today only well-behaved fake serial tests cover it.
