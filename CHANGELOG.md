# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). There are no releases yet.

## [Unreleased]

Tested with the simulator only. Nothing has been tested on a real truck.

### Added

- Read-only gate: an allowlist that every adapter command passes
- Echo check before every request is released, and no automatic protocol search
- J1850 PWM and ELM327 parsing, a serial link, and a collector with limited reconnects
- Simulator with 29 synthetic scenarios
- 42 detection rules with sources, and investigations with ranked hypotheses
- Local API, reports, exports, maintenance log, retention and backup
- Dashboard with 24 screens for desktop and phone (including the connection wizard, vehicle record and fuel log)
- MCP server with 41 tools (39 read-only, 2 that only create synthetic sessions), and an optional AI assistant that is off by default
- PowerShell scripts for setup, checks, demo, live use, backup and restore
- Continuous integration, dependency audits and a secret scan
- Vehicle, hardware and protocol research for the 2004 Ford Ranger
- Import of a fast external voltage recording (PicoScope-style CSV) with manual alignment, provenance and duplicate
  protection, shown in the dashboard beside adapter and module voltage. Tested with synthetic traces only
- Adapter-quirk rehearsal: a fake ELM327 with 50 named quirks, and serial-link and collector hardening. Simulation only
- Vgate vLinker FS USB adapter profile, a vehicle record with an optional local (gitignored) owner overlay, and a 15-step read-only connection wizard
- Fill-up log, full-tank fuel economy, and an exact distance/price/economy split of fuel spend. Expenditure is never treated as a diagnosis
- Differential playbooks for the intermittent electrical problem and for fuel expenditure; read-only playbook and guided-check endpoints and tools
- Research with an evidence class on every claim: Ford 3.0L specs, recalls and EPA economy, diagnostics, and the Vgate adapter
- First-connection guide for Windows: docs/FIRST-CONNECTION.md

### Changed

- The coolant rules RD-COOL-001 and RD-COOL-002 are labelled judgement: the old 111 C value came from the 2.3L thermostat and does not apply to the 3.0L V6
- The Ranger profile: transmission code D is a 5R44E automatic (Ford owner guide), hot-idle rpm is split by transmission, the cluster network is marked unconfirmed, and flex-fuel (VIN 8 V) is conditional
- Startup now asks ATI, AT@1 and ATDP (all already allowlisted) and checks the protocol number before the first reading
- MCP results hide the owner overlay by default (opt in with RANGERDANGER_MCP_PRIVATE=1)

### Fixed

- `latest()` no longer shows readings as valid when every signal stopped at once
- A lost echo on the ATZ probe could let a stub in the adapter's buffer complete as a request; the carriage return is now sent only after an exact, non-empty echo
- An adapter that connects and drops forever no longer reconnects forever
- The owner overlay loader refuses VINs hidden with invisible characters, separators or list splits, and refuses YAML aliases and deeply nested files
- `serve --live` now requires an explicit `--confirm-parked`
