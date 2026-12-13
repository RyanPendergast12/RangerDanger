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
- Dashboard with 21 screens for desktop and phone
- MCP server with 35 tools, and an optional AI assistant that is off by default
- PowerShell scripts for setup, checks, demo, live use, backup and restore
- Continuous integration, dependency audits and a secret scan
- Vehicle, hardware and protocol research for the 2004 Ford Ranger
- Import of a fast external voltage recording (PicoScope-style CSV) with manual alignment, provenance and duplicate
  protection, shown in the dashboard beside adapter and module voltage. Tested with synthetic traces only
