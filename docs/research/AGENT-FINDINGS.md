# Research findings

Summary of the logs in [agents/](agents/): six research logs from 2026-12-11, written from documents, data sheets and source code, and a security
review from 2026-12-12. No vehicle
or adapter was contacted. The numbering has gaps: there are no logs 04 and 05.

| Log | Topic | Full result |
|---|---|---|
| [01](agents/01-vehicle.md) | 2004 Ranger | [VEHICLE-COMPATIBILITY.md](VEHICLE-COMPATIBILITY.md), [PROTOCOL-ANALYSIS.md](PROTOCOL-ANALYSIS.md) |
| [02](agents/02-hardware.md) | Adapters and tools | [HARDWARE-COMPARISON.md](HARDWARE-COMPARISON.md), [buying guide](../HARDWARE-BUYING-GUIDE.md) |
| [03](agents/03-upstream.md) | Existing projects | [UPSTREAM-REPOSITORIES.md](UPSTREAM-REPOSITORIES.md) |
| [06](agents/06-detection.md) | Thresholds and codes | [detection-catalog.yaml](detection-catalog.yaml), `rules/`, `knowledge/dtc.yaml` |
| [07](agents/07-ai-mcp.md) | MCP, local AI, versions | The log itself |
| [08](agents/08-simulation.md) | ELM327 text and J1850 frames | The log itself |
| [09](agents/09-security.md) | Security and vehicle safety review | The log itself, `tests/test_security.py` |

## What shaped the design

| Finding | Effect |
|---|---|
| Only the engine computer uses J1850 PWM; CAN pins are live but carry no OBD-II responder | Protocol 1 is tried first |
| `ATSP` writes to the adapter's memory, `ATTP` does not | `ATTP1` is used and `ATSP` is refused |
| No voltage PID is expected | Voltage comes from the adapter and is labelled as such |
| Old J1850 vehicles may not tolerate requests closer than 100 ms | 100 ms is the default gap |
| Lost bytes could turn `0104` into `04`, which clears codes | Echo is verified before a request is released |
| Automatic protocol search could transmit on the airbag and ABS line | `ATTP0` is refused |
| Mode 03 replies on J1850 have no count byte, and silence is not "no codes" | Our own parser; silence is reported as unknown unless the PCM separately counts zero codes |
| python-OBD is GPL and clears codes; py-obdii loses J1850 codes | Own transport, Apache-2.0 |
| The 2.3L thermostat opens at about 104 C | The coolant warning starts at 111 C, high enough for the 2.3L. The lower V6 limit (106 C) is not used yet |
| At 1-2 samples per second, O2 switching and cranking dips cannot be measured | Rules avoid both; a separate logger is recommended |
| MCP tool hints are not enforcement | The read-only guarantee sits in the gate, not in MCP |
| `mcp` 2.x removed `FastMCP` | `mcp>=2.3,<3` with `MCPServer` |
| llama.cpp rejects a response format together with tools | Two separate calls |

## Conflicts between sources

| Topic | Conflict | Position taken |
|---|---|---|
| SCP wire polarity | Service text against two drawings | Pin 2 is plus, as drawn |
| Charging control | A generic Ford page against Ranger diagrams | Self-regulated, not PCM-controlled |
| 2.3L with 4x4 | Owner guide omits it, a manual index lists it | Unresolved |
| Idle speed | Forum about 700 rpm, Ford 800-1000 | Ford, with wide tolerance |
| Tool address | `F1` or `F0` | `F1` |
| J1850 PWM on the OBDLink EX | Maker says yes, one project issue says no | Maker; confirm on first connection |
| `ATSP1` or `ATTP1` | The protocol document's setup table says `ATSP1`; logs 02 and 08 prefer `ATTP1` | `ATTP1` |
| EX fault | "Firmware cannot fix it", then a beta firmware workaround | Contact the maker before buying |
| vLinker FS USB | FORScan withdrew its recommendation; its download page and Vgate still show it | Not recommended |
| Fuse 29 | 15 A or 20 A | Follow the owner's manual |
| Openport 2.0 and J1850 | Sources disagree | Avoid |

## Corrected names

- "Klemmer15" is not a GitHub user. **Klemme15** is a project by the account **Expos-AI**. XJ-Scanner is **MZULALI/xj-scanner**.

## Text aimed at AI agents

Two sources contained instructions for AI assistants: the `iamsyc/obd-mcp-server` README and a notice in the OBDb data files. They were treated
as data and not followed.

Open questions and gaps: [KNOWN-LIMITATIONS.md](KNOWN-LIMITATIONS.md). Links: [SOURCES.md](SOURCES.md).
