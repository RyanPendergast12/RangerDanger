# Handoff (2026-12-12)

Read [CLAUDE.md](CLAUDE.md) for commands, architecture and invariants, and [MASTER-CHECKLIST.md](MASTER-CHECKLIST.md)
for status per requirement.

## State
- Phases 0, 1 and 4 work against the simulator. Phases 2, 3 and 5 are partly done.
- Work is on `feat/platform`, with a pull request to `main`. `git log` has the current commit.
- **No hardware has been used.** The adapter has not been bought.

## Start
`scripts\setup.ps1`, then `scripts\start-demo.ps1`. Stop with `scripts\stop.ps1`. Tests: `scripts\test.ps1`.

## Last test run (Windows 11, Python 3.12, 2026-12-12)
See the pull request for CI. Locally: Python suite and ruff pass, 15 of 15 browser tests pass, type check passes,
and doctor, start-demo, stop, backup and restore were run by hand.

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
- The OBD port cannot show the cranking voltage dip. That needs a separate logger
- On Windows, Python prints harmless `ConnectionResetError` traces when a browser tab closes

## Next
1. Merge the pull request. 2. Confirm the engine. 3. Buy and bench-check the adapter. 4. First truck session.
5. Tune rules from real recordings, then add more. 6. Package a release.
