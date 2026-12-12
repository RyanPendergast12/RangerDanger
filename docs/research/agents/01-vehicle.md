# 01 - Vehicle research log (2004 Ford Ranger Edge 4x4, US)

Access date for every source: 2026-12-11. Outputs: [VEHICLE-COMPATIBILITY.md](../VEHICLE-COMPATIBILITY.md), [PROTOCOL-ANALYSIS.md](../PROTOCOL-ANALYSIS.md).

## Key findings

1. Only the PCM speaks J1850 PWM. The DLC also carries ISO 9141 and CAN, but no OBD-II responder is documented there.
2. `$42`, `$1F`, and Mode `$0A` should not be expected. VIN over Mode `$09` is not guaranteed.
3. The alternator is self-regulated, not PCM-controlled. Running voltage is 13-15 V.
4. The PCM grounds the starter relay, so a PATS fault can cause a **no-crank**.
5. Ford's typical hot idle is 800-1000 rpm on the 4.0L, higher than an owner-reported 700.

## Sources

Path prefixes used below:

- `CM` = `https://charm.li/Ford/2004/Ranger%204WD%20V6-4.0L%20VIN%20E/Repair%20and%20Diagnosis/`
- `CM3` = `https://charm.li/Ford/2004/Ranger%204WD%20V6-3.0L%20VIN%20U/Repair%20and%20Diagnosis/`
- `CCS` = `Powertrain%20Management/Computers%20and%20Control%20Systems/`
- `STP` = `CCS` + `Testing%20and%20Inspection/Scan%20Tool%20Testing%20and%20Procedures/`

charm.li is a third-party archive of the factory service manual. The content appears to be Ford's, but the hosting is unofficial and its licensing is not established. **Cite facts only. Do not copy its tables, diagrams, or PID lists into the repo.**

| ID | Source | Read | Applies to |
|---|---|---|---|
| S1 | NHTSA vPIC, `https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/1FTZR45E*4*?format=json&modelyear=2004`; same with D, U, V and with R14, R15, R44 | Full | 2004 Ranger VIN patterns |
| S2 | Ford 2004 Ranger Owner Guide, `https://www.therangerstation.com/resources/manuals/2004_ford_ranger_owners_manual.pdf`; also `https://web.archive.org/web/20141222123517id_/http://www.fordservicecontent.com:80/Ford_Content/catalog/owner_guides/04ranog3e.pdf` | Relevant sections | All 2004 Ranger |
| S3 | `https://charm.li/Ford/2004/` (model index) | Index | 2004 Ford |
| S4 | CM + CCS + `Information%20Bus/Description%20and%20Operation/Communications%20Network/` | Full | 2004 Ranger 4WD 4.0L |
| S5 | CM + `Diagrams/Connector%20Views/Data%20Link%20Connector/` | Image | Same |
| S6 | CM + `Diagrams/Electrical%20Diagrams/Powertrain%20Management/Information%20Bus/` (14-1, 14-2) | Images | Same |
| S7 | CM + STP + `Reference%20Values/Typical%20Diagnostic%20Reference%20Values/4.0L%20Ranger%20%28A%2FT%29/` and the `%28M%2FT%29` page | Images | 4.0L |
| S8 | CM3 + STP + `Reference%20Values/Typical%20Diagnostic%20Reference%20Values/3.0L%20Ranger%20%28A%2FT%29/` and the `%28M%2FT%29` page | Most images | 3.0L VIN U |
| S9 | CM + STP + `Generic%20OBD%20II%20PID%20List/` and `Ford%20PID%20List/`; text copy of similar lists at `https://carloop.github.io/community/documents/200304PIDs.pdf` | Generic list full; Ford list in part | Ford 2003/2004, multi-model |
| S10 | CM + STP + `Freeze%20Frame%20Data/` | Part 1 | Ford 2004, multi-model |
| S11 | Ford 2004 MY OBD System Operation Summary for Gasoline Engines: `https://www.fordtechservice.dealerconnection.com/vdirs/diagnostics/pdf/OBDSM404.pdf` (June 20, 2003) and a later revision, `https://web.archive.org/web/20131125144428id_/http://www.motorcraftservice.com:80/vdirs/diagnostics/pdf/OBDSM407.pdf` | Relevant sections | All 2004 Ford gasoline |
| S12 | CARB Final Regulation Order, 13 CCR 1968.2 (2003 text), `https://arb.ca.gov/regact/obd02/fro1968-2.pdf` | Section (f) in part | California MY2004+ |
| S13 | 13 CCR 1968.2, current text, `https://www.law.cornell.edu/regulations/california/13-CCR-1968.2` | (d)(2.2.5) | Permanent-code phase-in |
| S14 | Owner forum post, `https://www.therangerstation.com/forums/threads/2004-ranger-computer-question.191711` | Full | One 2004 4.0L 4WD |
| S15 | `https://www.cars.com/research/ford-ranger-2004/trims` | **Snippet only** (403) | Edge 4WD trims |
| S16 | `https://github.com/twhitehead/notes-obd2elm327edb` | Header parts | 1995 Mustang |
| S17 | `https://en.wikipedia.org/wiki/OBD-II_PIDs` | In part | Generic PID numbering |
| S18 | CM and CM3 + `Engine%2C%20Cooling%20and%20Exhaust/Cooling%20System/Thermostat/Specifications/`; hot idle: CM + `Powertrain%20Management/Tune-up%20and%20Engine%20Performance%20Checks/Idle%20Speed/Specifications/` and CM3 + `Specifications/Mechanical%20Specifications/Fuel%20Delivery%20and%20Air%20Induction/Idle%20Speed/` | Full | 3.0L, 4.0L |
| S19 | CM + `Starting%20and%20Charging/Charging%20System/Description%20and%20Operation/Principles%20of%20Operation/` | Full | 2004 Ranger |
| S20 | CM and CM3 + `Specifications/Electrical%20Specifications/Charging%20System/Alternator/` | Full | 3.0L, 4.0L |
| S21 | CM + `Starting%20and%20Charging/Charging%20System/Testing%20and%20Inspection/Initial%20Inspection%20and%20Diagnostic%20Overview/` | Full, with table image | 2004 Ranger |
| S22 | CM + `Specifications/Electrical%20Specifications/Battery/` | Full | 2004 Ranger |
| S23 | Bosch Starting Systems, `https://www.boschautoparts.com/documents/647135/1488079/Starting%20Systems.pdf` | **Snippet only** | Generic |
| S24 | CM + `Starting%20and%20Charging/Charging%20System/Description%20and%20Operation/Standard%20Models%20%28Non%20Bi-Fuel%29/` | Full | Generic Ford; judged not applicable |
| S25 | CM + `Diagrams/Electrical%20Diagrams/Starting%20System/System%20Diagram/` (20-1, 20-2) and `Starting%20and%20Charging/Starting%20System/Description%20and%20Operation/` | Full | 2004 Ranger |
| S26 | CM + `Accessories%20and%20Optional%20Equipment/Antitheft%20and%20Alarm%20Systems/Description%20and%20Operation/` | Full | 2004 Ranger |
| S27 | Same section + `Testing%20and%20Inspection/Diagnostic%20Trouble%20Code%20Tests%20and%20Associated%20Procedures/Expanded%20DTC%20Descriptions/` | Image | 2004 Ranger |
| S28 | `https://www.carcomplaints.com/Ford/Ranger/2003/tsbs/tsb-16610.shtml` | Summary; bulletin not available | **2003** Ranger |
| S29 | `https://api.nhtsa.gov/recalls/recallsByVehicle?make=ford&model=ranger&modelYear=2004` | Component names | 2004 Ranger |
| S30 | ELM327 datasheet (ELM327DSI), `https://cdn.sparkfun.com/assets/learn_tutorials/8/3/ELM327DS.pdf` | Relevant sections | Genuine ELM327 |
| S31 | OnBoardDiagnostics.com network standards, `https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/908/OnBoardDiagnostics.com-_2D00_-OBD_2D00_II-Network-Standards.pdf` | Full | Generic |
| S32 | `https://www.ceias.nau.edu/capstone/projects/CSE/1999/Cars/documents/J1850_Summary.txt` | In part | Generic, mostly VPW |
| S33 | Opus IVS, `https://opusivs.com/support/oem-customer-support/obdii-msg/` | Fetch-tool summary, not raw page | Generic, Ford notes |
| S34 | `https://github.com/DaSonOfPoseidon/OBDCracker/issues/114` | Fetch-tool summary, not raw page | Generic; a project issue |
| S35 | `https://www.autosuccessonline.com/the-importance-of-testing-batteries-with-a-scope/` | **Snippet only** (403) | Generic |

## Conflicts

| Topic | Conflict | Resolution |
|---|---|---|
| SCP wire polarity | S4 text vs S5 and S6 drawings | Pin 2 = plus. Drawings agree with the standard |
| PCM-controlled charging | S24 vs S19, S20, and PCM pin tables | Not PCM-controlled |
| Cluster link | A FORScan forum snippet puts the cluster on SCP to the PCM; S4 says the cluster is alone on CAN | S4 |
| 2.3L 4x4 | Owner guide omits it; S3 lists a manual | Unresolved, shown as conditional |
| V6 EGR type | Owner-guide fuse table says "EGR stepper motor"; S7 and S8 show vacuum regulator plus DPFE | S7, S8 (engine-specific) |
| Idle speed | Owner forum snippet says about 700 rpm; Ford 800-1000 | Ford, with wide tolerance |
| Coolant temperature | Typical 160-200 vs thermostat fully open at 206.6-222.8 F | Keep both; no alarm at 200 F |
| Tool address | `F1` (S16) vs `F0` (S33) | `F1` |
| 100 ms request spacing | S30 caution vs S12 | Default to 100 ms |

## Unknown

- Actual support bitmap, reply latency, and poll rate on a real truck.
- Whether Modes `$05`, `$07`, and `$09` (VIN) respond.
- Mode `$22`: header, scaling, and which PIDs respond.
- Mode `$06` byte layout and limit-type flag (SAE J1979 not read).
- PCM and adapter behaviour during cranking.
- Ranger-specific cranking-voltage minimum and overheat threshold.
- Transmission pairing by engine; whether flex-fuel (`V`) was sold as an Edge 4x4.
- Relative frequency of no-start causes.

## Method notes

- Only wildcard VIN patterns were sent to vPIC. No real VIN was used.
- Ford's owner-guide host, cars.com, Edmunds, and the FORScan forum returned 403. Ford documents came from other hosts and the Internet Archive.
- The archive.org file `manualsonline-id-13fea262...` is the **2007** guide and was not used.
