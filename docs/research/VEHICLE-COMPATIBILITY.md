# Vehicle compatibility: 2004 Ford Ranger Edge 4x4 (US)

All sources accessed 2026-12-11. Source IDs (S1...) resolve to URLs in [agents/01-vehicle.md](agents/01-vehicle.md).

**Status**: `confirmed` = a Ford document or regulator database states it for this vehicle. `conditional` = depends on engine, build, or live probing. `unsupported` = documented absent, not documented where it should be, or postdates the vehicle. `unknown` = no adequate source.
**Confidence**: high / medium / low. Nothing here has been tested on a real truck. The live support bitmap always overrides this file.

## 1. Engines and VIN position 8

| VIN 8 | Engine | 4x4 | Edge 4x4 | Status | Conf. | Source |
|---|---|---|---|---|---|---|
| `E` | 4.0L SOHC V6 | Yes: regular cab and SuperCab | Yes | confirmed | high (Edge trim: medium) | S1, S2, S15 (snippet) |
| `U` | 3.0L V6 (Vulcan) | Yes: regular cab only in the towing tables | Yes, regular cab | confirmed | high (Edge trim: medium) | S1, S2, S15 (snippet) |
| `V` | 3.0L V6 flex-fuel | vPIC decodes it | Unknown | conditional | medium (EPA's 2004 file has no Ranger flex-fuel row, so this rests on vPIC pattern decoding only) | S1 |
| `D` | 2.3L I4 | Absent from the owner-guide 4x4 tables, but S3 indexes a 4WD 2.3L manual | Unlikely | conditional | low (conflict) | S1, S2, S3 |

- The owner-guide towing tables list only 3.0L and 4.0L under 4x4, and only 4.0L under 4x4 SuperCab. They do not label Edge rows for 4x4.
- vPIC decodes character patterns. It does not prove a combination was built.

### Transmissions

| Type | Detail | Status | Conf. | Source |
|---|---|---|---|---|
| Manual | Offered with 3.0L and 4.0L 4x4; 5-speed | confirmed | high (5-speed: medium) | S2 |
| Automatic | Offered with 3.0L and 4.0L 4x4; 5-speed | confirmed | high | S2, S7 |
| Door-label codes | `D` = 5R44E (automatic), `J` = 5R55E, `M` = 5-speed manual. Ford owner guide table covers all Ford trucks. Corrected 2026-12-14: `D` is confirmed (RANGER-3.0-VULCAN-SPECS.md 1.1) | confirmed | high | S2 |
| 3.0L pairs with 5R44E, 4.0L with 5R55E | Commonly assumed, not sourced here | unknown | - | - |

### Identification workflow

VIN is optional. Never log, transmit, or commit a full VIN. Send vPIC only a masked pattern such as `1FTZR45E*4*`.

1. **VIN given**: validate 17 characters locally, check position 10 = `4` (2004), read position 8 from the table above.
2. **No VIN**: ask for engine, transmission, and cab. Aids: underhood label, displacement marking, transmission code on the door label (S2).
3. **Live hint, 4.0L vs 3.0L**: Ford's reference tables list four O2 sensors for 4.0L (11, 12, 21, 22) and three for 3.0L (11, 12, 21) (S7, S8). Expected PID `$13`: `0x33` for 4.0L, `0x13` for 3.0L. *Inference, medium confidence. Treat as a hint, never as proof.*
4. **Still unresolved**: set `engine = unknown` and use only limits common to both engines.

Do not depend on Mode `$09` for the VIN (see section 3).

## 2. Modules and networks

Ford's service text says the vehicle has **three** networks, all wired to the DLC (S4).

| Module | Network | DLC pins | Generic OBD-II | Status | Conf. |
|---|---|---|---|---|---|
| PCM (includes PATS) | SCP = SAE J1850 PWM; the **only** module on it | 2 (+), 10 (-) | **Yes** | confirmed | high |
| Instrument cluster | CAN (**unconfirmed**: one source family, two pages of one service-manual mirror; a forum snippet says SCP) | 6 (+), 14 (-) | No | unconfirmed | low |
| Smart Junction Box (SJB; the "GEM" role) | ISO 9141 | 7 | No | confirmed | high |
| RCM (airbag) | ISO 9141 | 7 | No | confirmed | high |
| ABS | ISO 9141 | 7 | No | confirmed | high |
| 4WD control module | ISO 9141 | 7 | No | confirmed (4x4) | high |
| Separate "Central Security Module" | Not listed | - | - | unsupported | medium |

- Sources: S4 (text), S5 (DLC pinout), S6 (wiring diagrams). An owner's independent account agrees (S14).
- **Trap:** CAN pins are populated, but the PCM is not on CAN. Automatic protocol search may probe CAN or ISO 9141 and find no OBD-II responder. Select protocol 1 explicitly.
- Other DLC pins: 4 and 5 ground, 16 battery (always live, 20 A fuse F2.29), **13 module programming signal (never drive it)**. Pins 1, 3, 8, 9, 11, 12, 15 are unused (S5, S6).
- DLC location: under the instrument panel, between the steering column and the radio (S4).

## 3. OBD modes

| Mode | Expectation | Status | Conf. | Source / note |
|---|---|---|---|---|
| `$01` live data | Yes | confirmed | high | S9 |
| `$02` freeze frame | Yes, limited set (section 4) | confirmed | high | S9, S10 |
| `$03` stored DTCs | Yes | confirmed | high | S11, S12 |
| `$04` clear DTCs | Exists. **Forbidden: writes state** | - | - | Also resets readiness (S11) |
| `$05` O2 test results | No Ranger-specific evidence | unknown | - | Probe support first |
| `$06` monitor results | Yes, J1850 TID/CID format | confirmed | high | S11 |
| `$07` pending DTCs | Ford describes pending DTCs; the mode itself is not confirmed in a Ranger document | conditional | medium | S11 |
| `$08` control | Mentioned by Ford. **Forbidden: actuation** | - | - | S11 |
| `$09` vehicle info | Ford says Mode 09 is handled. CAL ID expected. **VIN and CVN were mandated only from MY2005** | conditional | medium | S11, S12 |
| `$0A` permanent DTCs | No. Phase-in began MY2010 (50% / 75% / 100% for 2010 / 2011 / 2012) | unsupported | high | S13 |
| `$22` Ford enhanced | PID names are public; Ranger support unverified | conditional | low | S9, S16 |

## 4. Mode `$01` PIDs

Ford's 2004 manual publishes a generic PID list by **acronym** (S9). It is shared across Ford models, so individual entries may not apply here. Hex numbers are the standard J1979 assignments (S17).

### Expected

| PID | Ford acronym | Freeze frame | Note |
|---|---|---|---|
| `$00` | - | - | Support bitmap. Always query first |
| `$01` | CCNT and readiness | - | MIL, DTC count, monitors |
| `$03` | FUEL SYS1/2 | Yes | |
| `$04` | LOAD | Yes | |
| `$05` | ECT | Yes | |
| `$06`-`$09` | SHRT/LONG FT1, FT2 | Yes | Both V6 engines have two banks |
| `$0C` | RPM | Yes | |
| `$0D` | VSS | Yes | |
| `$0E` | SPARKADV | No | |
| `$0F` | IAT | No | |
| `$10` | MAF | No | MAF-based engine |
| `$11` | TP | No | |
| `$13` | - | - | O2 locations. Implied, not listed by Ford |
| `$14`, `$15`, `$18` | O2S11, O2S12, O2S21 | No | Both V6 engines |
| `$19` | O2S22 | No | **4.0L only** |
| `$1C` | OBD SUP | No | |

Listed by Ford but doubtful here: `$12` AIR status (no AIR pump in the Ranger reference tables) and `$1E` PTO.

### Not expected

| PID | Meaning | Status | Conf. | Why |
|---|---|---|---|---|
| `$42` | Control module voltage | **unsupported** | medium | Not in Ford's list; mandated only for MY2005+ on CAN (S9, S12) |
| `$1F` | Run time | **unsupported** | medium | Same |
| `$0B` | MAP | unsupported | medium | Not in the list; the V6 tables show MAF and DPFE, not MAP (S7-S9) |
| `$2F`, `$33` | Fuel level, barometric pressure | unsupported | medium | Same as `$42` |
| `$21`, `$30`, `$31` | MIL distance, warm-ups, distance since clear | unsupported | medium | Same as `$42` |
| `$0A` | Fuel pressure | unsupported | medium | Not in the list (S9) |

"Unsupported" here is a prediction from documents. If the live bitmap reports one of these, use it.

**Consequences:** derive run time on the host from RPM. Get voltage from the adapter (`AT RV`) and label it "adapter-measured at DLC pin 16", not "PCM voltage".

### O2 trim quirk

Ford lists SHRTFT12 at **95-100%** in normal operation and says per-sensor trim is unsupported (S7-S9). Do not raise a fuel-trim fault from byte B of `$15`.

## 5. Reference values

From Ford's "Typical Diagnostic Reference Values" (S7 for 4.0L, S8 for 3.0L). Ford states values **may vary +/-20%**. Generic PID readings are taken in Park or Neutral. These are typical values, not pass/fail limits.

| Signal | 4.0L A/T | 4.0L M/T | 3.0L A/T | 3.0L M/T |
|---|---|---|---|---|
| Hot idle rpm (also S18) | 800-1000 | 800-1000 | 880-920 | 800-830 |
| MAF, hot idle (g/s) | 3.5-5.1 | 3.5-5 | 3.7-4.8 | 3.7-4.8 |
| MAF, 2500 rpm (g/s) | 13-17 | 13-17 | 11.5-13 | 13-17.5 |
| Load, hot idle (%) | 10-25 | 10-25 | 17-21 | 17-21 |
| Load, 2500 rpm (%) | 20-24 | 20-24 | 27-30 | 24-27 |
| Spark, hot idle (deg) | 13-17 | 13-17 | 16-18 | 16-18 |
| Spark, 2500 rpm (deg) | 27 | 27 | 24 | 24 |
| Short-term trim (%) | +/-10 | +/-10 | +/-10 | +/-10 |
| Long-term trim (%) | +/-20 | +/-20 | +/-20 | +/-20 |

| Signal | Value | Conf. | Source |
|---|---|---|---|
| ECT, typical | 160-200 (printed "DEG"; read as F, so 71-93 C) | medium | S7, S8 |
| Thermostat, 3.0L and 4.0L | Starts to open 90 C (194 F); fully open 97-106 C (206.6-222.8 F) | high | S18. Source prints "197-106 C", a typo |
| Upstream O2 | Crosses 0.45 V at least once every 3 s in closed loop | high | S7 |
| Overheat threshold | No Ford number found | unknown | - |

Do not alarm at 200 F: the thermostat is not fully open until about 207-223 F.

## 6. Charging and battery

| Item | Value | Conf. | Source |
|---|---|---|---|
| Regulator | Internal to the generator. **Not PCM-controlled** | high | S19, S20 |
| Engine running | 13-15 V at the battery | high | S21 |
| No-load test, 2000 rpm | 13.0-15.0 V at generator B+ | high | S20 |
| Temperature behaviour | Set voltage is higher when cold, lower when warm | high | S19 |
| Key off | Nominal "12 volts"; no state-of-charge table found | high | S21 |
| Parasitic draw | Less than 0.050 A | high | S22 |
| OBD monitors suspended | Below 11.0 V | high | S11 |
| Cranking minimum | 9.6 V is a common rule of thumb, not a Ranger spec | low | S23 (snippet) |

The same manual has a generic "PCM-controlled charging" page (S24). It conflicts with the Ranger circuit description (A, S, and I circuits), the parts specification, and the Ranger PCM pin tables, which show no generator command or monitor. Treated as not applicable.

## 7. Readiness monitors

| Monitor | Expected | Conf. | Basis |
|---|---|---|---|
| Misfire, fuel system, components | Supported, continuous | high | S11 |
| Catalyst | Supported | high | Downstream O2 sensors (S7, S8) |
| EVAP | Supported | high | Tank pressure sensor and vent valve (S7, S8) |
| O2 sensor, O2 heater | Supported | high | S7, S8 |
| EGR | Supported | medium | DPFE signal and EGR vacuum regulator (S7, S8) |
| Secondary air | Not supported | medium | No AIR pins in the tables |
| Heated catalyst, A/C refrigerant | Not supported | medium | Not described in S11 |

Battery disconnection or code clearing resets readiness (S11). A recent reset is itself a useful clue when chasing a battery-connection fault.

## 8. Mode `$06` (J1850 TID/CID)

From Ford's 2004 OBD summary (S11). It covers all Ford gasoline engines, so **only show TIDs the truck returns**.

| TID | CID | Test | Conversion |
|---|---|---|---|
| `$01` | `$11`, `$21` | Upstream O2 amplitude | Volts; scale not stated |
| `$03` | `$01`, `$02` | O2 switch point, upstream / downstream | x 0.00098 V |
| `$04` | `$11`, `$21`, `$12`, `$22` | O2 heater current, min and max | x 0.003906 A |
| `$10` | `$11`, `$21` | Catalyst switch ratio, bank 1 / 2 | x 0.0156 |
| `$10` | `$10`, `$20` | Catalyst index ratio, bank 1 / 2 | x 0.0156 |
| `$26`-`$28`, `$2A`-`$2D` | `$00` | EVAP tests | (raw - 32768) x 0.00195 inH2O |
| `$61`-`$65` | `$00` | EVAP tests, new 2004 strategies | (raw - 32768) x 0.00195 inH2O |
| `$42` | `$11`, `$12` | DPFE hose, upstream / downstream | (raw - 32768) x 0.0078 inH2O |
| `$45` | `$20` | EGR stuck open | x 0.0000763 V |
| `$49` | `$30` | EGR flow | (raw - 32768) x 0.0078 inH2O |
| `$4B` | `$30` | EGR vacuum regulator duty | x 0.0000305 "percent" (as printed) |
| `$50` | `$00` | Total misfire rate | Percent; scale not stated |
| `$53` | `$00`-`$0A` | Misfire by cylinder | Percent; scale not stated |
| `$54`, `$55` | `$00` | Highest misfire, catalyst / emission type | Percent; scale not stated |
| `$56` | `$00` | Cylinder events tested / required | Events |

- EVAP defaults mean "not run", not "pass": `-64 inH2O` for `$26`-`$2D`, `0.0` for `$61`-`$65`.
- `$4B` as printed gives 0-2 for a 16-bit value, so it looks like a fraction, not a percentage. Show raw until verified.
- Which limit is minimum or maximum, and the exact byte layout, come from SAE J1979 (paywalled, not read). Treat as **unknown**.

## 9. Mode `$22` enhanced PIDs (all unverified on this truck)

Only a few diagnostically useful entries are listed. Names and numbers are from Ford's multi-model lists (S9, S10). **They do not publish byte scaling**, so show raw bytes only and ship this disabled by default.

| PID | Name | Why it matters |
|---|---|---|
| `1172` | VPWR, PCM supply voltage | Would replace the missing `$42` |
| `1101` bit 3 | CPP/PNP, clutch or Park/Neutral switch | Start interlock |
| `1101` bit 2 | 4X4L, 4WD low requested | 4x4 state |
| `16C1` | Fuel level | |
| `1674` | Transmission fluid temperature | A/T only |
| `11B6` | Transmission selector position | A/T only |
| `16D3`-`16D6` | Misfire freeze frame: rpm, load, speed, IAT | Better than generic freeze frame |

## 10. Intermittent no-start: what the sources support

Starter-relay coil path (S25): ignition switch START -> fuse F2.21 (5 A) -> transmission range sensor (A/T, P or N) **or** clutch pedal switch (M/T) -> relay coil -> **PCM pin 44 supplies ground**. The relay contact is fed by fuse F1.7 (40 A) and feeds the starter solenoid.

| Suspect | Evidence | Visible over OBD-II? |
|---|---|---|
| Corroded or loose battery terminals | Owner guide says to clean corrosion and keep cables tight (S2) | Indirectly: adapter voltage, readiness reset. A connection can read normal at rest and fail under load |
| PATS key not read | Lives in the PCM. Indicator flashes rapidly or stays on. A second coded key or metal on the ring can interfere (S2, S26) | B1213, B1232, B1600, B1601, B1602, B1681, B2103, B2431 (S27). Probably needs enhanced DTC reads, not Mode `$03` (inference) |
| **PATS causes no-crank, not just no-start** | The PCM grounds the starter relay (S25) | As above |
| Clutch switch or range sensor | In series with the relay coil (S25) | `1101` bit 3, unverified |
| Starter relay, fuses F2.21 and F1.7 | S25 | No |
| Fuel pump shut-off switch (cranks, no start) | Reset button under the right side of the glove box (S2) | No |
| No PCM communication plus no start | 2003 Ranger TSB 16610 summary (S28). 2004 applicability unknown | Loss of communication is itself a finding |

No 2004 Ranger recall component in NHTSA's list concerns starting (S29). How common each cause is: **unknown**.

## 8. Local overlay (owner-specific facts, never committed)

`vehicle-profiles/ford/ranger-2004.yaml` is public and generic. Facts about one particular truck go in a local overlay file
read from the gitignored data folder: `data/vehicle-local/ranger.yaml` (the whole `/data/` folder is ignored). A synthetic
example with fake values is committed as `vehicle-profiles/ford/ranger-2004.local.example.yaml`. The overlay never overrides
a measured value or a live discovery result; it adds context, and every item says who reported it.

```yaml
schema: 1
profile: ford/ranger-2004            # which public profile it belongs to
owner_reported:                      # each item is a label read by the owner, never measured
  engine: {value: "3.0L", basis: "VIN 8th character and engine label", evidence: OWNER-REPORTED}
  transmission_code: {value: D, evidence: OWNER-REPORTED}
  notes: [free text]
battery:
  model: str | null                  # as printed on the label
  rated_cca: int | null              # label value, cold-cranking amps
  installed_date: date | "unknown"   # unknown is allowed and means unknown, not "new"
  health: "unknown"                  # only ever "unknown" or a dated measurement from a bench or load test
odometer: {km: number | null, as_of: date}
incident_log:                        # prior events as the owner or a mechanic described them
  - {date: date | "unknown", summary: str, attributed_to: str, source: owner | mechanic, evidence: OWNER-REPORTED}
notes: [free text]
```

Rules for the overlay: no VIN, masked or not (17-character VIN-like strings must be refused at load); no spending figures
(fill-ups live in the database); nothing here feeds a detection rule; assistant and report output labels everything from this
file `OWNER-REPORTED`. A missing file is normal and means "no owner context". The loader is `src/rangerdanger/vehicle_record.py` (`yaml.safe_load`, unknown keys ignored, VIN-like strings refused,
result exposed read-only through `GET /api/vehicles/{id}/record`). Owner-specific label values (engine and EVAP family codes,
build month, paint, axle and transmission codes of this truck) belong in this file, not in public documents.

Loader behaviour (`src/rangerdanger/vehicle_record.py`):

- The file is read up to 64 KiB and parsed with a `yaml.SafeLoader` subclass that refuses aliases, anchors, explicit tags and merge
  keys, and caps the document at 5000 nodes and 12 levels of nesting. Any loader failure (including `RecursionError`, `MemoryError`
  or an oversize integer) gives status `refused` with a plain message. The loader never raises, so the record, the wizard,
  investigations and the AI context keep working.
- VIN refusal. Text is first normalised with NFKC (full-width digits become ASCII) and format and control characters (zero-width,
  soft hyphen, bidi) are removed. The file is refused if the raw text, any parsed value, neighbouring list items or mapping values
  joined together, or the cleaned result holds a 17-character window of the VIN alphabet (no I, O, Q) with at least one digit AND
  one letter. That includes a VIN inside a longer token. Text spaced out or grouped with single spaces, hyphens, dots or underscores
  is collapsed and checked too, with an extra shape test (the last four characters are digits); words of four or more letters end a
  run, to keep ordinary notes loadable. A 17-character string of only letters, or only digits, is NOT treated as a VIN. Some unusual
  notes may be refused by mistake; the message asks the owner to reword them. Neither the message nor any log repeats the text.
- The `evidence:` values written in the file are ignored: everything from it is `OWNER-REPORTED`.
