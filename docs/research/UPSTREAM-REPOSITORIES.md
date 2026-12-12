# Upstream repositories

Researched 2026-12-11. Licences, stars and dates come from the GitHub API and PyPI on that day; "file says" means the LICENSE file (or the source headers) was opened. No upstream code was run, and nothing was tested on a vehicle. This is engineering guidance, not legal advice.

## Decisions in brief

1. **Write our own small ELM327 transport on `pyserial`.** Do not depend on python-OBD or py-obdii.
2. **License RangerDanger under Apache-2.0.** Take no GPL, CC BY-SA or CC BY-NC-SA code or data into the repository.
3. **Reimplement ideas from XJ-Scanner and Klemme15 without copying.** Both are GPL-3.0.
4. **Build our own J1850 PWM fake adapter for tests.** The best-known emulator has no J1850 support and a non-commercial licence.

## The two named inspirations: names corrected

| As given | What exists |
|---|---|
| XJ-Scanner by "Klemmer15" | [MZULALI/xj-scanner](https://github.com/MZULALI/xj-scanner). `QQQQaq1/xj-scanner` and `ale-vz/xj-scanner` are copies by other accounts, not GitHub forks. |
| User "Klemmer15" | No such GitHub user (404). **Klemme15**, without the "r", is a *project*, not a user. |
| Repo "Expos-AI" | Expos-AI is the *account*. Its diagnostics project is [Expos-AI/Klemme15](https://github.com/Expos-AI/Klemme15). |

All four public repos of Expos-AI: `Klemme15` (BMW diagnostics), `Dusk` (browser dark mode), `Phosphor` (AIO cooler screens) and `expos-ai.github.io` (a redirect). Only Klemme15 is relevant. Private repos, if any, cannot be seen.

## Summary table

"PWM" = SAE J1850 PWM, the bus this project targets on the 2004 Ranger. Dates are the last commit; releases are in brackets.

| Project | Licence: GitHub / file says | Last commit (release) | Stars | PWM | Verdict |
|---|---|---|---|---|---|
| [MZULALI/xj-scanner](https://github.com/MZULALI/xj-scanner) | GPL-3.0 / GPLv3 | 2026-11-10 (none) | 592 | No (Chrysler SCI) | Reimplement ideas |
| [Expos-AI/Klemme15](https://github.com/Expos-AI/Klemme15) | GPL-3.0 / GPL-3.0-or-later | 2026-12-11 (v0.99.54 beta, 2026-12-11) | 18 | No (D-CAN, K-line) | Reimplement ideas |
| [brendan-w/python-OBD](https://github.com/brendan-w/python-OBD) | GPL-2.0 / GPLv2; package metadata says "only", source headers say "or later" | 2025-04-07 (v0.7.3, 2025-04-07) | 1347 | Yes | Don't use |
| [PaulMarisOUMary/OBDII](https://github.com/PaulMarisOUMary/OBDII) (`py-obdii`) | MIT / MIT | 2026-12-11 (v0.10.5b, 2026-07-09) | 76 | Yes, with open bugs | Don't use now; watch |
| [october-dev/car-use](https://github.com/october-dev/car-use) | MIT / MIT | 2026-12-05 (none) | 19 | Simulated only | Reimplement ideas; may borrow with notice |
| [Ircama/ELM327-emulator](https://github.com/Ircama/ELM327-emulator) | NOASSERTION / **CC BY-NC-SA 4.0** | 2026-09-17 (v4.0.0, 2026-09-17) | 718 | **No mention in code or docs** | Don't use |
| [Hawk-on/fordiag](https://github.com/Hawk-on/fordiag) (Rust) | MIT / MIT | 2026-10-20 | 0 | No (Ford CAN) | Reimplement the allowlist design |
| [ayhammouda/obd-mcp-server](https://github.com/ayhammouda/obd-mcp-server) | Apache-2.0 / Apache-2.0 or MIT | 2026-12-07 (no GitHub release) | 3 | No (CAN by default) | Reimplement ideas |
| [MrMosesMichael/vehicle-diag](https://github.com/MrMosesMichael/vehicle-diag) | MIT / MIT | 2026-12-11 | 0 | Named; only VPW simulated | Reimplement ideas |
| [barracuda-fsh/pyobd](https://github.com/barracuda-fsh/pyobd) | GPL-2.0 / GPLv2 | 2026-11-27 (v1.20, 2026-11-27) | 1295 | Appears in its code; not studied | External tool |
| [fr3ts0n/AndrOBD](https://github.com/fr3ts0n/AndrOBD) | GPL-3.0 / GPLv3 | 2026-12-04 (V2.7.10, 2026-07-06) | 2223 | Yes | External tool |
| [FORScan](https://forscan.org/home.html) | Proprietary | (Windows v2.3.72, 2026-11-19) | n/a | Yes, listed as "FORD SCP" | External tool, cross-check |
| [RealDash-extras](https://github.com/janimm/RealDash-extras) | Unlicense / Unlicense; the app is proprietary | 2026-05-11 | 202 | Not checked | Optional later export |
| [collin80/SavvyCAN](https://github.com/collin80/SavvyCAN) | MIT / MIT | 2026-12-10 (V243_2, 2026-12-02) | 1978 | No | External tool, later CAN vehicles |
| [hardbyte/python-can](https://github.com/hardbyte/python-can) | LGPL-3.0 / LGPLv3 | 2026-12-10 (v4.6.1, 2025-08-12) | 1634 | No | Later CAN vehicles only |
| [cantools](https://github.com/cantools/cantools) | MIT / MIT | 2026-12-10 (45.3.1, 2026-12-04) | 2346 | No | Later CAN vehicles only |
| [udsoncan](https://github.com/pylessard/python-udsoncan) | MIT / MIT | 2026-10-26 (v1.26.1, 2026-06-25) | 754 | No | Later, behind the allowlist |
| [can-isotp](https://github.com/pylessard/python-can-isotp) | MIT / MIT | 2026-11-29 (v2.0.7, 2025-05-14) | 321 | No | Later CAN vehicles only |
| [commaai/opendbc](https://github.com/commaai/opendbc) | MIT / MIT | 2026-12-09 (v0.3.1, 2026-04-22) | 3646 | No | Don't use for the Ranger |
| [OVMS3](https://github.com/openvehicles/Open-Vehicle-Monitoring-System-3) | NOASSERTION / mostly MIT, exceptions marked per file | 2026-12-06 (tag 3.3.006) | 890 | No hits | Ideas only |
| [linklayer/pyvit](https://github.com/linklayer/pyvit) | NOASSERTION / GPLv3 | 2019-03-03 (**archived**) | 514 | No | Don't use |
| [OBDb/Ford-Ranger](https://github.com/OBDb/Ford-Ranger), [OBDb/SAEJ1979](https://github.com/OBDb/SAEJ1979) | CC-BY-SA-4.0 / same | 2026-12-11, 2026-11-27 | 1, 52 | No (CAN headers) | Reference only |

Only pyvit is archived.

## Licences in plain words

- **GPL (python-OBD, XJ-Scanner, Klemme15, AndrOBD, pyobd).** If we ship their code, or ship a program built on importing it, the combined program must be offered under the GPL. An Apache or MIT label on our own files would not remove that. Reading them, learning from them and writing our own version is fine. Running them as separate programs is also fine.
- **"GPL-2.0-only" is stricter still.** It cannot be combined with Apache-2.0 or GPL-3.0 code. python-OBD contradicts itself: its package metadata says "only" and its file headers say "or later". Relying on the friendlier reading would be a guess.
- **LGPL (python-can).** We may depend on it unmodified from a permissive project, provided users can replace it and the notices are kept. Changes to the library itself stay LGPL.
- **CC BY-NC-SA (ELM327-emulator).** Not an open-source licence: it bars commercial use. Do not vendor it or make it a dependency.
- **CC BY-SA (OBDb).** Commercial use is allowed with credit, but adapted data must stay CC BY-SA. Copying it in would put part of our repo under a second, share-alike licence.
- **No licence means no permission.** Several small OBD MCP servers have none (listed below).
- **Fault-code text is a trap.** python-OBD's and Klemme15's generic code titles are GPL (Klemme15 credits python-OBD for its set). Write our own descriptions and record a source for each.

**Working rule:** whoever implements a feature inspired by a GPL project works from the idea list below, not from the GPL source open beside them. Don't copy code, wording, tables, thresholds or JSON.

## The inspirations in depth

### XJ-Scanner

**What it is.** About 2,000 lines of Python and Arduino code. An Arduino Nano bridges a 1991-95 Jeep engine computer (Chrysler SCI) to a laptop. The notable part is the agent layer: `AGENTS.md` routes to three skills, `hookup`, `scan` and `first-contact`.

**What it isn't.** It is not read-only. It erases codes, resets fuel trim, runs actuators, commands idle speed and has a raw-byte `--send`. Safety is mostly instructions to the agent plus an engine-off check on actuator tests. It was tested on one car. Two bundled report tools look for a "Long-term fuel trim (%)" column, while the logger now writes "counts from 128". In `drive_report.py` the missing column makes every row get skipped.

**Ideas to reimplement**

1. `DEMO` as a port name, so the whole path runs without a car, and "prove the laptop side first" as a setup step.
2. Layered connection diagnosis: check computer to adapter, then adapter to car, then response sanity. Stop at the first failed layer and name the one fix.
3. Skills keyed to what the person says ("any codes?", "log my drive").
4. A quirks page per vehicle: raw value, formula, source, and how a reading can mislead. Its worked example is a wrong trim formula that cost a day of testing.
5. Fast and slow polling groups: quick signals every cycle, slow ones in rotation. This matters on a slow request/response link.
6. Reports that split a drive by operating condition (idle, cruise, deceleration).
7. Stating what the data cannot show, not only what it does.
8. A sweep of which parameters this particular vehicle answers. Ours must stay inside the allowlist.

### Klemme15

**What it is.** A large C#/.NET desktop app, CLI and headless server for E-series BMWs. Layers are transport, channel, backend, scanner and app. A `VirtualCar` sits at the transport layer, so tests and demo mode exercise the real stack. Knowledge lives in JSON files. The author confirms it on one E90.

**What it isn't.** It is not read-only: it clears faults, codes modules and runs service functions. Its headless mode only reads, but has no password.

**Ideas to reimplement**

1. **Diagnostic chains as data:** require, measure, ask, compute, then verdict, with sources. Read-only by design, using a tiny expression language that cannot reach files or the car. It ships three: vacuum leak, charging and warm-up. All three topics suit the Ranger.
2. **Session recording and replay at the transport layer**, so every page works on a replay. An unknown request gets no reply. Raw recordings contain the VIN and are labelled private.
3. **A shareable snapshot** with the VIN removed, a plain zip with checksums, opened read-only in a browser.
4. **Intermittent-fault watcher:** a ring buffer saves the period before and after a trigger.
5. **Fault triage** into fix now, check and background, with the reason shown.
6. **Root-cause grouping:** several low-voltage or lost-contact faults are presented as one likely cause.
7. **Baselines by operating point, not time**, from warm-engine data only, stating how many cars are behind them. "Your own healthy car" is the best baseline.
8. **Sustained-drift detection** (a running total), so one odd sample does not raise an alarm. It is explicitly not a failure forecast.
9. **Link watch:** say that the car went quiet instead of showing a frozen value.
10. **Evidence status on everything:** confirmed on a car, simulated only, or modelled.
11. **Symptom-first entry** for owners who have no code.
12. **Hostile-car tests:** damaged frames and wrong answers fed to every parser.
13. **Privacy by default:** no account or telemetry, and CI that blocks personal email addresses. We should add a VIN check.

## Other projects

### python-OBD: don't use

- **For:** mature, and its J1850 PWM parsing handles multi-frame replies, including service 03.
- **Python versions:** 0.7.3 lists Python 3.9-3.13, not 3.14. It pins `pint==0.24.*`; pint 0.24.4 lists up to 3.12, and 3.14 first appears against the newer 0.26.2. It may still work on 3.14; that was not tested.
- **Safety:** one private write method carries AT and OBD traffic, but there is no allowlist hook. `CLEAR_DTC` (service 04) is built in, `query(force=True)` skips the support check, and callers can define custom commands. Enforcing our policy would mean wrapping the serial port or patching private methods.
- **Maintenance:** no commits since April 2025. `autopi-io/py-obd` is 80 commits ahead and 96 behind; `barracuda-fsh/python-OBD` is 19 ahead and 10 behind. Both are GPL-2.0, so a fork does not solve the licence problem.

### py-obdii: the permissive alternative, not ready for this truck

MIT, Python 3.8-3.14, with a clean transport base class where an allowlist could sit. However, three open bugs hit our exact use case:

- [#18](https://github.com/PaulMarisOUMary/OBDII/issues/18): the fault-code parser assumes a CAN count byte, so non-CAN service 03 replies lose codes.
- [#19](https://github.com/PaulMarisOUMary/OBDII/issues/19): J1850 multi-frame merging drops and reorders service 03/07 bytes. The merge code was read and matches the report.
- [#21](https://github.com/PaulMarisOUMary/OBDII/issues/21): negative responses are returned as data.

**A diagnostic tool that silently loses fault codes is worse than one that fails.** Revisit if these are fixed. Use the three issues as test cases for our own parser.

### Simulators

ELM327-emulator is the usual choice, but it has no J1850 mention in its code or docs, its licence is non-commercial, and it installs GPL python-OBD. car-use (MIT) has a standard-library simulator that reproduces legacy reply shapes, including service 03 without a count byte; its docs say those protocols have not been tried on real cars. Write our own fake transport, checking its frames against public documentation and, later, real Ranger captures.

### MCP servers, skills and agents

| Project | Licence | Worth noting |
|---|---|---|
| ayhammouda/obd-mcp-server | Apache-2.0 or MIT | Seven typed read tools, no raw tool, default-deny policy in the core, VIN replaced by a fingerprint, loopback only. No Windows support. |
| MrMosesMichael/vehicle-diag | MIT | A skill that labels each claim measured, documented or pattern, and picks the cheapest test that separates causes. Its server has an optional clear-codes path: do not copy that. |
| october-dev/car-use | MIT | Agent skill, fault scenarios and benchmark tasks. Includes clear-codes and motion-control paths: do not copy those. |
| Hawk-on/fordiag | MIT | Review skill, and an allowlist with no "raw bytes" variant. The transport re-parses the outgoing text before sending. |
| [mbohaychuk/OBD-II-MCP-Server](https://github.com/mbohaychuk/OBD-II-MCP-Server) | Apache-2.0 | Recording replay and NHTSA recall lookup. Bundles OBDb data. |
| [noahtuckernt999/obd-ii-mcp](https://github.com/noahtuckernt999/obd-ii-mcp) | MIT | Read-only, with replay files and a dashboard. |
| [petrpatek](https://github.com/petrpatek/obd2-mcp-server), [janspoerer](https://github.com/janspoerer/mcp_obd_ii), [iamsyc](https://github.com/iamsyc/obd-mcp-server) | None reported | Don't reuse code. |
| [naxnax-hub/obd-mcp-esp32s3](https://github.com/naxnax-hub/obd-mcp-esp32s3) | MIT | MCP on a CAN-only microcontroller. Not usable on PWM. |

Verdict: none is a dependency. Build a thin MCP layer over our own service, with typed read tools only.

### FORScan

Proprietary, and the best independent check on Ford-specific codes. Its site lists Ford vehicles from 1996, and "FORD SCP" and "FORD 9141" among its buses. It no longer recommends generic "ELM327" adapters and suggests OBDLink or vLinker models. No licence agreement was found on the site. Compare results by hand; do not automate it, extract its data or copy its text. It can also clear and program, so it sits outside our read-only promise.

### CAN tools (SavvyCAN, python-can, cantools, udsoncan, can-isotp, opendbc)

None supports J1850, so none helps with the Ranger's PWM bus. Add them when a CAN vehicle is supported. udsoncan can also write, so it would have to sit behind our allowlist. opendbc's package needs Python below 3.13, and its Ford files are for later CAN vehicles.

### OVMS, AndrOBD, RealDash, OBDb

- **OVMS:** its own hardware module, aimed mostly at EVs. Useful pattern: a uniform metric name for each value, independent of vehicle.
- **AndrOBD:** a handy phone cross-check with PWM support, demo mode, CSV export and an MQTT plugin. It can clear codes.
- **RealDash:** documents an XML channel description and a CAN-style stream, and the extras repo is public domain. A later one-way export is possible; skip it until someone asks.
- **OBDb Ford-Ranger:** its 2004 evidence is only a list of *unsupported* CAN requests, and its signals use CAN headers. It has no usable PWM data for this truck.

## Why our own transport

The safety promise is that no forbidden command can reach the adapter. That is simplest to prove when one function writes to the port:

1. Callers pass a typed command, never a string. There is no raw variant.
2. The writer checks the final bytes against a fixed allowlist of services and AT commands, and rejects control characters so `0100\r04` cannot smuggle a second command.
3. Tests assert that 04, 08, all other services and unlisted AT commands are refused.

AT commands need the same scrutiny, because some change what goes on the bus or persist in the adapter. Runtime dependency: `pyserial` (BSD). Its last release, 3.5, predates current Python versions, so test it on 3.12-3.14.

## Licence recommendation: Apache-2.0

- Permissive, so shops, hobbyists and companies can all use it.
- Includes an express patent grant, which MIT lacks.
- States that contributions come in under the same licence, and that trademarks are not granted.
- Compatible with the MIT and BSD dependencies we would use.

Costs: a longer text, notices to preserve, and no combining with GPL-2.0-only code, which we are avoiding anyway. MIT is a fine second choice if brevity matters most. Choose GPL-3.0 only if keeping derivatives open matters more than adoption; it would also allow reuse of XJ-Scanner and Klemme15 code.

Also add a third-party notices file, a source field on every vehicle-profile entry and fault description, and a CI check that fails on GPL or non-commercial dependencies.
