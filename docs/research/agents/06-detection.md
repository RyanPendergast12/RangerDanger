# 06 Detection engineering

Scope: diagnostic thresholds and reasoning for `docs/research/detection-catalog.yaml` (30 rules) and `knowledge/dtc.yaml` (157 codes). Researched 2026-12-11. No part of this has been tested on the truck.

## Main findings

1. Ford's own 2004 gasoline OBD document is public and gives typical test conditions and limits. It is the basis for the fuel trim, O2, catalyst, thermostat, idle, speed and plausibility rules. Its values are "typical", not this truck's calibration.
2. The 2.3L Ranger uses an electrically heated 220 F (104 C) thermostat. A fixed "over 100 C is hot" rule would raise false alarms, so overheat limits depend on the engine.
3. Adapter voltage has about 2 % typical error before calibration (about 0.3 V at 14 V). Charging limits are set below the textbook 13.5 V for that reason.
4. At 1-2 Hz, O2 switching frequency cannot be measured. Use "stayed on one side for 20 samples" and spread, never a switch count.
5. Generic calculated load at idle varies too much between engines and tools for a fixed limit. Load uses a learned baseline only.
6. The ELM327 data sheet says J1979 before April 2002 forbade J1850 requests more often than every 100 ms, and advises caution on older vehicles. `min_request_interval_ms` currently defaults to 50; 100 is the safer default until the truck proves otherwise.

## Sources

All accessed 2026-12-11. Confidence is for the claim as used here.

| Key | URL | Supports | Confidence |
|---|---|---|---|
| FORD04 | https://www.fordtechservice.dealerconnection.com/vdirs/diagnostics/pdf/OBDSM404.pdf | 2004 MY monitor conditions, limits, Ford P1 codes, readiness reset, 11.0 V cut-off, 2.3L thermostat | High (Ford; typical values) |
| OWN188 | https://www.manualsdir.com/manuals/602443/ford-2004-ranger-v2.html?page=188 | Idle, trim and transmission relearning after battery disconnect | High (owner's guide copy) |
| OWN12, OWN14 | https://www.manualsdir.com/manuals/602443/ford-2004-ranger-v2.html?page=12 and `?page=14` | Charging lamp, 2.3L fail-safe cooling, O/D OFF flashing, overheat advice | High (owner's guide copy) |
| ENGDATA | https://www.manualsdir.com/manuals/602442/ford-2004-ranger-v1.html?page=231 | Three engine choices, firing order, plug gap | High (owner's guide copy) |
| CARB02 | https://arb.ca.gov/regact/obd02/fro1968-2.pdf | Pending and confirmed codes, blinking lamp for damaging misfire, 40 warm-up erase | High |
| CCR | https://www.law.cornell.edu/regulations/california/13-CCR-1968.2 | Thermostat test within 20 F of regulating temperature | High (current text, not the 2004 text) |
| CFR2222 | https://www.law.cornell.edu/cfr/text/40/85.2222 | Readiness evaluation; one unset monitor allowed for 2001 and newer | High (states may differ) |
| ELM | https://www.scantool.net/scantool/downloads/103/elm327dsh.pdf | Voltage accuracy, error messages, 200 ms default wait, J1850 spacing | High for genuine ELM327, low for clones |
| DEDTC | https://www.dmv.de.gov/vehicleservices/inspections/pdfs/dtc_list.pdf | Generic P0 code identities | High (has a few scan typos) |
| FP1A-D | https://www.aa1car.com/trouble-codes/ford_codes_p1000-p1299.htm, `..p1300-p1499.htm`, `..p1500-p1699.htm`, `..p1700-p1999.htm` | Ford P1 identities | Medium (trade list with typos) |
| GOMOG | https://gomog.com/allmorgan/RoadsterCodes.html | Second check of Ford P1 descriptions | Medium (enthusiast copy) |
| P1000 | https://www.vehicleservicepros.com/training-and-resources/tech-tips/article/21077195/ask-the-expert-what-does-a-p1000-dtc-code-mean-for-a-technician | P1000 = self-tests incomplete, no lamp | High |
| AA1_TRIM | https://www.aa1car.com/library/what_is_fuel_trim.htm | +/-10 % normal band, vacuum leak versus delivery pattern | Medium (trade) |
| MOTOR_TRIM | https://www.motor.com/magazine/pdfs/102003_05.pdf | Total trim, load pattern, 10-point bank difference | Medium-high (trade magazine) |
| VSP_TRIM | https://www.vehicleservicepros.com/industry-news/article/53089875/fuel-trim-finding-a-vacuum-leak-and-performance-issues-using-fuel-trim-data-2018-02-15 | Total trim and vacuum leak pattern | Medium (trade) |
| AA1_BATT | https://www.aa1car.com/library/2003/us20310.htm | Resting voltage, 13.5-14.5 V charging | Medium |
| TRS_CHG | https://www.therangerstation.com/tech/charging-system-troubleshooting/ | 12.6 V resting, 13.5-14.5 V running | Medium (Ranger community) |
| AA1_ECT | https://www.aa1car.com/library/coolant_sensors.htm | Coolant and intake sensors agree when cold | Medium |
| AA1_MAF | https://www.aa1car.com/library/maf_sensors.htm | About 1 g/s per litre at idle; dirty MAF reads low | Medium-low |
| GEARS_MAF | https://gearsmagazine.com/magazine/mass-air-flow-misconceptions/ | That rule was 27 % off on average; airflow check at wide throttle | Medium-high (tested nine vehicles) |
| AA1_O2, AA1_CAT | https://www.aa1car.com/library/o2sensor.htm, https://www.aa1car.com/library/p0420_dtc.htm | 0.45 V midpoint; upstream versus downstream comparison | Medium |
| SIGMA | https://github.com/SigmaHQ/sigma-specification/blob/main/specification/sigma-rules-specification.md | Rule fields, status and level meanings | High |
| SIGMAC | https://github.com/SigmaHQ/sigma-specification/blob/main/specification/sigma-correlation-rules-specification.md | Event count, ordered sequence, time span | High |
| ELASTIC | https://github.com/elastic/detection-rules/blob/main/rules/windows/credential_access_bruteforce_admin_account.toml | Triage guide layout inside a rule | High |

Not used as authority:

- A 2002 Ranger 2.3L page (workshop-manuals.com) lists the thermostat starting to open at 205 F but fully open at 188-195 F, which contradicts itself.
- A 2003 Ranger charging specification of 13.0-15.0 V appeared only in a search summary; the site could not be reached to confirm it.
- Ford bulletin 03-16-1 (4.0L SOHC intake leaks causing P0171/P0174) is named by repair sites, but no Ford copy was found. The intake gasket stays a hypothesis only.

## Thresholds

S = sourced. A = adapted from a source. J = engineering judgement.

| Measure | Sourced value | Rule value | Basis |
|---|---|---|---|
| Charging, running | 13.5-14.5 V | Low < 13.0 V, high > 15.2 V | J, allows adapter error |
| Resting battery | 12.45 V = 75 %, about 12.2 V = 40 % | < 12.2 V | A |
| Ford suspends self-tests | < 11.0 V | < 11.0 V | S |
| Thermostat | 192-195 F (89-91 C) typical; 220 F (104 C) on 2.3L | Context for limits below | S |
| Elevated coolant | none found | 111 C (2.3L or unknown), 106 C (V6) | J |
| Overheat | Ford fail-safe at 270 F (132 C) head temperature | 118 C | J |
| Warm-up failure | 175 F (79 C) not reached in 300-800 s at >= 15 mph and 30 % load | 79 C, 800 s, 24 km/h, 30 % | S |
| Normal total trim | +/-10 % | +/-12 % for 60 s | A |
| Ford lean fault | LTFT > 25 % and STFT > 5 % | Early warning at LTFT 20 % | A |
| Vacuum leak | High at idle, falls with rpm | Idle >= 10, cruise <= 6, gap >= 8 points | Pattern S, numbers J |
| Bank difference | About 10 points is too much | >= 10 points for 120 s | A |
| Idle MAF | About 1 g/s per litre, poor accuracy | 0.6-2.0 x litres | J |
| Wide-throttle airflow | About 90 % of theoretical is good | < 65 % | J |
| Upstream O2 stuck | > 60 s without a switch, 20-60 % load, after 180 s | 90 s and 20 samples on one side of 0.45 V | A |
| O2 overvoltage | > 1.1 V | > 1.1 V for 5 s | S |
| Catalyst | Switch or index ratio > 0.75 per bank, > 0.60 shared pipe | Voltage spread ratio >= 0.70, three sessions | J, only analogous |
| Misfire | 1-2 % emissions; 4-40 % catalyst damage | Codes only | S |
| Idle error | 100 rpm under or 200 rpm over target | Same, against learned idle | A |
| Cold-soak sensors | Agree within 1-2 degrees; Ford limit 50 F (28 C) after 6 h | 10 C low, 28 C medium | A |
| Throttle versus load | Load > 60 % with TP < 2.4 V, or load < 30 % with TP > 2.4 V | 50 % throttle equivalent | A |
| Missing speed | 50 % load and 2400 rpm (manual) | Same, 10 s | A |
| Communication errors | Error meanings only | 20 % of requests in 60 s | J |

Two slips in the Ford document were corrected by reading, not by a second source: its rich limit is printed without minus signs, and its idle text swaps the over and under values given in its table.

## What OBD cannot show

- No direct fuel pressure, compression, oil pressure, exhaust back-pressure, coolant level, brake or wheel-bearing data. Airflow and trims give only indirect hints.
- Mode 01 has no misfire counter. Between codes, a mild misfire is invisible. Ford's J1850 Mode 06 does report misfire and catalyst results, so a read-only Mode 06 request would be the most useful later addition.
- Cranking voltage dips, O2 waveforms and short dropouts are too fast for 1-2 Hz.
- Signals are polled one after another, so "simultaneous" values can be a second or more apart. Compare only steady states.
- A flashing check-engine lamp is not visible; only its commanded on/off state is. Ask the driver.
- Adapter voltage is measured at the OBD port, not at the battery.
- `module_voltage`, `run_time` and `map` may not be supported on a 2004 truck. Check the support bitmaps and mark dependent rules "not evaluated".
- Some transmission faults never light the lamp, so read codes every session.
- The PCM hides faults by substituting default values and by disabling tests (under 11.0 V, or with fuel below 15 %).

## Ideas taken from Sigma and Elastic

- Keep `status` (experimental, test, stable) per rule. Start every rule as experimental.
- Use Sigma's level meanings: critical only where probability is close to certain. Sigma calls the lowest level `informational`; this catalog uses `info`.
- Make correlation a separate rule type: event count (COMM-002, DTC-002), and ordered sequence (low voltage, then codes, then readiness reset).
- Follow Elastic by shipping triage steps, false-positive notes and next actions inside the rule.
- Add three things SIEM rules lack: a minimum sample count, an operating-state gate, and a "not evaluated" result that differs from "passed".

## Build order

1. DATA-001 and the shared operating-state code (idle, cruise, warm, closed loop).
2. COOL-001, ELEC-001, ELEC-002, MISF-001, DTC-001, EMIS-002.
3. FUEL-001 to FUEL-005, COOL-003, PLAUS-001.
4. Baseline rules once five healthy sessions exist: LOAD-001, IDLE-001, COOL-002.
5. EMIS-001 and AIR-002 stay experimental until real logs exist.

Open items before trusting limits: engine, transmission type, supported PIDs, adapter voltage offset, and how the PCM answers after key-off.

## DTC file notes

- 107 generic and 50 Ford codes. Each code was checked by script against the sources it cites, apart from 13 that Ford lists only as a range (for example P0300 to P0310).
- Meanings, causes and severity are our own summaries. Causes are common possibilities, not statistics.
- P1244 and P1245 (alternator load) are left out because two sources give opposite high/low meanings.
- Codes marked `depends` need hardware or calibration details this truck has not confirmed.
