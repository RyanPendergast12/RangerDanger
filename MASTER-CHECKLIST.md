# Master checklist

Updated 2026-12-14. **Tested** means an automated test or a recorded run covers it, against the simulator only.
**Implemented** means it exists but nothing proves it yet. Nothing is validated on a truck.

| Area | Requirement | Status | Evidence or gap |
|---|---|---|---|
| Research | Vehicle, protocol, hardware, upstream, detection, MCP, simulation, security | Implemented | docs/research, with sources and confidence |
| Safety | Allowlist at the transport layer | Tested | test_core, test_security |
| Safety | Request verified by adapter echo before it runs | Tested | test_security, fake adapter; hardware validation pending |
| Safety | No automatic protocol search, rate floor, bounded reconnects, battery limit | Tested | test_collector, test_security |
| Safety | Parked confirmation before a live connection | Tested | test_services |
| Engine | Adapter discovery, baud detection, USB serial | Hardware validation pending | fake serial tests only |
| Engine | Bluetooth serial | Hardware validation pending | uses the same COM port code |
| Engine | J1850 PWM parsing, checksums, malformed replies | Tested | published fixtures and simulator |
| Engine | CAN and ISO 9141 vehicles | Not started | refused with a clear error |
| Engine | PID discovery, stored and pending codes, freeze frame, readiness, VIN (masked) | Tested | simulator; hardware validation pending |
| Engine | Mode $06 results | Tested | raw values; Ford scaling unverified |
| Engine | Permanent codes | Tested | reported as no answer; not expected before model year 2010 |
| Engine | Ford Mode $22 data, ABS, airbag, 4WD and cluster modules | Not started | excluded from this release on purpose |
| Telemetry | Source, unit, time, freshness, validity and support for every signal | Tested | /latest |
| Telemetry | Recording, export, min/max-preserving downsampling | Tested | test_services |
| Telemetry | Import of a fast external voltage recording (PicoScope-style CSV), manual alignment, provenance, atomic and duplicate-safe | Tested | test_logger_import, synthetic traces only; no real PicoScope file seen (docs/research/PICOSCOPE-CSV-FORMATS.md); no cranking rule |
| Detection | 42 rules with sources, false positives and tests | Tested | test_rules proves each one is exercised |
| Detection | Windows, rate, correlation, baseline, recurrence, suppression, stale data | Tested | test_rules |
| Detection | 150 or more rules | Not started | grows with real data |
| Investigation | Evidence, contradictions, ranked hypotheses, missing data, next steps, resolution | Tested | test_services |
| Ghost Hunter | Recurrence, shared conditions, startup comparison, before/after repair | Tested | test_services |
| Simulator | 29 deterministic scenarios through the real pipeline | Tested | test_core |
| AI | Evidence-cited answers, fallback without AI, unsafe-advice filter, read-only tools | Tested | fake endpoint, plus manual runs on a local Qwen model |
| AI | Search over bundled documents | Tested | keyword search, no embeddings |
| MCP | 33 read-only and 2 simulation tools over stdio | Tested | official client; not tried inside Claude Code |
| Maintenance | Records, reminders, odometer, trends | Tested | test_services |
| Maintenance | Predictions | Not started | needs real history; trends are labelled experimental |
| Reports | HTML, Markdown, JSON | Tested | PDF through the browser's print |
| Privacy | Retention, export, deletion, audit log, backup | Tested | earlier backups are not deleted |
| Scripts | setup, doctor, demo, live, mcp, test, backup, restore, stop | Tested | test_scripts and manual runs; start-live needs an adapter |
| Dashboard | All 21 screens on the real API, desktop and phone | Tested | 15 browser tests; screenshots in assets |
| Dashboard | External logger voltage beside adapter and module voltage, with provenance and point budget | Tested | browser tests on the synthetic demo; the module line is proven only with mocked responses because the simulator records no module voltage |
| Dashboard | Screen reader and Vite dev proxy | Implemented | not tried |
| Dashboard | Connecting an adapter from the Hardware manager | Hardware validation pending | only the empty state was checked |
| CI | Windows and Linux, dashboard, audits, secret scan | Tested | all six jobs passed on pull request 1 |
| Hardware | First connection to the truck | Hardware validation pending | adapter (Vgate vLinker FS USB) bought, not arrived; guide: docs/FIRST-CONNECTION.md |
| Hardware | Vgate vLinker FS USB profile (identity from banner, firmware reported only if readable) | Tested | fake adapter only; J1850 PWM support unconfirmed on a real bus |
| Safety | Adapter quirks: SEARCHING, BUS INIT, auto protocol, port contention, USB loss, echo faults, flapping reconnects | Tested | 50 quirks in a fake ELM327; real adapter behaviour unverified |
| Onboarding | 15-step read-only connection wizard (API and dashboard) | Tested | simulation and mocked blocked cases; never run on hardware |
| Vehicle | Vehicle record with evidence classes and an optional local owner overlay (VIN-like text refused) | Tested | public profile is owner-reported, nothing measured |
| Fuel | Fill-up log, full-tank economy, spend decomposition | Tested | 44 tests, 12 mutants killed; synthetic data only; no OBD fuel-rate data used |
| Investigation | Differential playbooks (electrical, fuel expenditure) and read-only guided checks | Tested | thresholds marked judgement where unsourced; no verdicts |
| AI | Evidence classes in retrieval, advice filter, tool-call caps, MCP owner scrub, 8087 test guard | Tested | mocks only; live local-model inference not used; filter is a net, not a guarantee |
| Packaging | Installer or signed release | Not started | |
