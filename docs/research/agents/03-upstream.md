# Agent 03: upstream research log

2026-12-11. Output: [UPSTREAM-REPOSITORIES.md](../UPSTREAM-REPOSITORIES.md).

## Done

- Read repository metadata, releases and licence files through `gh api`; package metadata from PyPI.
- Searched GitHub for XJ-Scanner, Klemmer15 and spelling variants, Expos-AI, OBD MCP servers, skills, simulators and J1850 projects. Four web searches.
- Shallow-cloned to the session temp folder and read, never run: xj-scanner (and one copy), Klemme15, the other Expos-AI repos except Dusk, python-OBD, py-obdii, ELM327-emulator, car-use, fordiag, vehicle-diag and three MCP servers.
- Read in depth: nearly all of xj-scanner's host code, docs and skills. For Klemme15: README, architecture, legal and main feature docs, plus selected core source. Not every file of Klemme15.
- FORScan: home, documentation and download pages.

## Not found

- GitHub user `Klemmer15`, and user `Klemme15`: 404. The project is `Expos-AI/Klemme15`.
- A repository named `Expos-AI`: it is an account.
- A FORScan licence agreement (`/license.html` is 404), and FORScan documentation for this truck.
- Any usable J1850 PWM data for the 2004 Ranger in OBDb.
- J1850 support in ELM327-emulator.
- A permissive library with proven J1850 PWM support on a real Ford.
- Public repos at two guessed names for "OBDMind" and "IndAutomation", which appear in MCP directories.

## Not verified

- python-OBD and pint on Python 3.14: judged from metadata, not run.
- Which modules on the owner's truck use PWM and which use ISO 9141. One forum post says a 2004 4.0L 4WD has both, varying by module. Confirm on the vehicle.
- Star counts are popularity only. xj-scanner has 592 stars one month after creation and one tested car.

## Text aimed at AI agents

Two sources contain instructions to AI assistants: the `iamsyc/obd-mcp-server` README (clone and run its installer) and a notice in the OBDb data files (tell the user about contacting them before shipping a product). They were treated as data and not followed. The OBDb licence terms are covered in the main document.
