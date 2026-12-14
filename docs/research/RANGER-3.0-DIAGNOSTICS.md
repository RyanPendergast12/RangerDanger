# 2004 Ford Ranger 3.0L: diagnostics research

Written 2026-12-14 (all web pages accessed that day unless stated). Read-only research for RangerDanger. **Nothing here has been tested on a truck.** Companion data: [ranger-3.0-reference.yaml](ranger-3.0-reference.yaml) (68 entries, ids `REF-*`). Identity codes, specs, fluids, recalls and the EPA table are covered by another research pass.

Evidence classes: **MC** MANUFACTURER-CONFIRMED, **AR** AUTHORITATIVE-RESEARCH, **CR** COMMUNITY-REPORTED, **UA** UNVERIFIED-ASSUMPTION. Community anecdotes are never diagnoses; every pattern below is "something to check".

## Evidence quality summary

| Area | Best evidence | Class | Main gap |
|---|---|---|---|
| Fuel-trim fault limits, misfire windows, thermostat monitor, O2 and catalyst monitors | Ford 2004 OBD summary OBDSM404, read in full text on 2026-12-14 | MC | "Typical" values for all Ford gasoline engines, not Ranger specific |
| 3.0L hot-idle MAF, load, rpm, thermostat 90 C start-to-open | Ford Ranger service-manual pages read by an earlier repo pass (2026-12-11) | AR | Not re-read today; pages are mostly images; +/-20 % tolerance |
| Battery state of charge, load test | Discover Battery (maker) pages | AR | Not Ford or Interstate; rest time not stated |
| Voltage drop, cranking minimum, parasitic draw | Fluke, AA1Car, Snap-on, NHTSA bulletins | CR | No Ranger spec for cranking volts, starter amps, or drop limits |
| Charging voltage 13.0-15.0 V | Ford 2004 Escape 3.0L page (read) and Ranger page (repo pass) | AR | Ranger page not re-read |
| Coolant warning, fan-on temperature | Nothing found | UA | **No Ford overheat number for the 3.0L** |
| Network topology, CAN on this truck | Forum posts only | CR/UA | Section 418-00 not obtained |
| 3.0L failure patterns | Forums, vendor guides, one TSB seen only in a search summary | CR | TSB number/text not opened |
| Fuel spend arithmetic | Our arithmetic on assumed inputs | UA | Illustrative only |

Counts in the YAML: MC 18, AR 23, CR 20, UA 7; 17 entries are marked as judgement.

## What the existing repo gets wrong or cannot support

1. **The 111 C / "106 C for V6" coolant story.** Ford's OBDSM404 says the 2.3L Ranger uses a heated 220 F (104 C) thermostat instead of the usual 192 F; the repo's 111 C is that 104 C plus 7 C. The Ranger manual's 3.0L/4.0L thermostat spec says opens at 90 C and is fully open at about 97-106 C. **106 C is the thermostat's fully-open range, not an overheat limit.** No Ford warning or overheat temperature for the 3.0L was found. 111 C, 118 C and 106 C are all judgement. RD-COOL-002's basis ("hottest thermostat Ford describes", 104 C) is a 2.3L fact, and the 3.0L thermostat is cooler, so 111 C is a very late warning for a V6 with a normal thermostat. KNOWN-LIMITATIONS.md should say the 106 C idea came from a misreading of the fully-open range. The "Ford fail-safe near 132 C / 270 F" quoted in RD-COOL-001 was not found in OBDSM404 (searched for 270, CHT, FMEM); keep it as judgement until sourced.
2. **Cluster on CAN** (`ranger-2004.yaml` modules list): no source supports it for this truck. Only a forum post says 2004 was Ford's first CAN year for these trucks. Label it unconfirmed. Pin 6/14 population would not prove an active network.
3. **Hot idle rpm** is 880-920 (A/T) or 800-830 (M/T) per Ford; the profile merges them to 800-920.
4. **Fuel-trim "normal" bands**: Ford's fault limits (LTFT beyond +25 % with STFT beyond +5 %) are the only manufacturer numbers; the +/-10 % bands are trade rules of thumb (judgement). Ford's own typical LTFT band of +/-20 % is wide and sits close to the fault point.
5. **Ford's rich limit** is printed without a minus sign ("LONGFT < 25 %"); read as about -25 %, the repo already notes the slip.
6. **EGR** on the V6 Ranger: the repo already notes the owner guide says "stepper motor" while Ford tables show DPFE plus vacuum regulator; unresolved.

## 1. Mode 01 availability, DTC families, network

**Expected supported (AR, from Ford PID lists via repo research):** the standard engine set (load, ECT, STFT/LTFT per bank, RPM, speed, spark advance, IAT, MAF, throttle, O2 sensor locations and voltages, OBD standard, MIL/DTC status, readiness). **Expected unsupported:** module voltage (0x42), run time (0x1F), MAP (0x0B), fuel level (0x2F), baro (0x33), MIL distance (0x21), warm-ups and distance since clear (0x30/0x31), fuel pressure (0x0A). Ambient temperature (0x46) is a reasonable addition to the expected-unsupported list but is a prediction (UA); the live bitmap always wins. Permanent codes (Mode 0A) are not expected before MY2010 (AR).

Mode 22 enhanced PIDs exist on Ford trucks but are forbidden here (invariant 1); nothing is documented about them and none are needed.

**DTC families seen for this engine class** (sourced only where noted):

| Family | Meaning | Source class |
|---|---|---|
| P0171 / P0174 | Lean bank 1 / bank 2: LTFT > +25 % and STFT > +5 % | MC (OBDSM404) |
| P0172 / P0175 | Rich | MC |
| P0300-P0306, P0316 | Misfire (P0316 = misfire in first 1000 revs) | MC |
| P1336, P1309 | No cam/crank synchronisation | MC (listed with the misfire monitor; not 3.0L-specific) |
| P0125 / P0128 | Insufficient temperature for closed loop; thermostat monitor | MC |
| P0133 / P0153 | Slow upstream O2 response | MC |
| P0420 / P0430 | Catalyst efficiency: switch or index ratio | MC (method), trade articles for symptoms |
| P0340, P0335 | Cam, crank circuit | MC generic; Vulcan synchroniser link is CR |
| P0401 and the DPFE family | EGR flow | MC generic; V6 Ranger EGR hardware unresolved |
| P0442 / P0455 | EVAP leak classes | MC generic (EVAP monitor, 0.040 in and 0.020 in tests) |
| P1000 | OBD readiness not complete after reset | CR/AR; specific text not re-read |
| P1131-P1151 | Old Ford O2 lean/rich-stuck codes | Present in repo knowledge; not re-sourced here |

**OBD connector (AR, J1962 summaries; the standard itself is paywalled):** pin 2 J1850 Bus+, pin 10 Bus-, pin 7 ISO 9141 K, pin 15 L-line, pin 6 CAN High, pin 14 CAN Low, pin 4 chassis ground, pin 5 signal ground, pin 16 battery positive. **Caution:** J1962 connectors are populated per the protocols the vehicle uses; a populated pin does not prove an active network, and an empty one does not prove its absence. The adapter must never transmit on pins 6/14/7/15 except as the guarded link allows.

**Topology (CR/UA):** PCM on J1850 PWM (pins 2 and 10), address 0x10 (AR via repo S4/S30). Other modules (ABS, RCM, junction box/GEM, 4x4) are said to use ISO 9141-2 or PWM; Ford manuals for other vehicles describe ISO 9141 as a fault-memory read bus. Section 418-00 of the 2004 Ranger manual was not obtained. Whether a second responder answers on PWM is a live-truck question.

## 2. Fuel, air, O2

**Closed-loop trim.** Ford: long-term trim at a calibrated limit plus a deviation in short-term trim means a lean or rich fault; both are multipliers in the PCM and shown as percent adders (MC). Ford's lean fault is LTFT beyond +25 % with STFT beyond +5 %; the rich fault is about -25 % with STFT below -10 % (MC; sign inferred).

| Reading | Meaning | Class |
|---|---|---|
| STFT swings about +/-10 % at idle/cruise | Normal closed-loop hunting | CR (trade rule, judgement) |
| LTFT within about +/-5-8 % | Healthy range often quoted | CR (judgement) |
| LTFT +10 % or more, sustained | Worth looking at | CR (judgement) |
| LTFT +/-15 % | No source gives a Ford meaning; treat as "approaching the 20 % reference range" | UA |
| LTFT toward +/-20-25 % | Close to Ford's fault limit; P0171/P0174 or P0172/P0175 follow | MC (limit), CR (wording) |

**Patterns (CR, rank causes, never diagnose):** positive trim at idle that falls when rpm is held near 1500-2000 favours unmetered air (vacuum or intake leak); trim that stays high favours fuel delivery (pump, filter, regulator, injectors) or a contaminated MAF; a V6 showing both banks lean favours a shared cause (MAF, fuel pressure, intake), one bank only favours that bank's side (leak at one intake runner, one O2 sensor, one exhaust leak). The repo's idle-high/cruise-low rule is therefore a pattern, not a threshold. Bank 1 is the cylinder-1 (passenger/right) bank on the V6 Ranger per forum posts (CR); confirm on the truck. Ford lists short-term trim per sensor as unsupported on this truck, so do not use PID 0x15 for trim.

**MAF and load (AR, repo copy of Ford reference values; +/-20 % tolerance, Park/Neutral):** hot idle 3.7-4.8 g/s, 2500 rpm 11.5-13 g/s (A/T) or 13-17.5 (M/T); load 17-21 % idle, 27-30 % (A/T) or 24-27 % (M/T) at 2500 rpm; spark 16-18 deg idle. The repo's profile line (MAF 3.7-4.8) is correct for hot idle. The generic "1 g/s per litre" rule (CR) gives about 3 g/s and is lower than Ford's figure; prefer Ford.

**O2 sensors.** Voltage swings about 0.1-0.9 V around 0.45 V (CR; MC for the 0.45 V switch-point TID). Ford's fault floors: more than 60 s without a switch, or fewer than 5 switches in 30 s in test conditions (MC); upstream sensors cross 0.45 V at least once per 3 s in closed loop (AR). A trade article claims 5-7 transitions per second at 2500 rpm for multiport engines; that conflicts with Ford's floor and with usual bench experience, so it is not used as a limit (flagged). **The adapter polls about 1 Hz at best and cannot measure switching frequency or waveform**; only "voltage never crossed 0.45 V for N seconds" and Mode 06 amplitude are visible. Heater warm-up of 20-60 s is a trade figure (CR). The catalyst monitor compares rear to front switch counts or signal length (ratio near 0 good, near 1 poor) (MC); the pass limit and TID scaling (x0.0156) are unverified on the truck. Monitors are described as running once per driving cycle at part-throttle closed-loop conditions; they cannot be forced.

## 3. Cooling

- **Thermostat (AR):** starts to open 90 C (194 F); fully open about 97-106 C. Ford monitor text calls 195 F a typical thermostat (MC); 192 F is the usual standard part (MC); a 220 F high-temperature thermostat with a heater is used on the **2.3L Ranger only** (MC).
- **Warm-up test (MC):** P0125/P0128 expects ECT to reach regulating temperature minus 20 F (typical 175 F / 79 C) within 300-800 s of driving at about 15 mph or more and about 30 % load; one pending/confirmed code needs a 2 h soak to clear. The repo's RD-COOL-003 uses this correctly.
- **Overheat warning, fan-on temperature:** **not found (UA).** A forum post's 215-223 F fan-on was not used. The 3.0L Ranger reportedly uses an engine-driven clutch fan (CR), so fan-on temperature may not exist as a PCM-controlled event. Coolant temp PID readings cannot show coolant level or fan clutch condition.
- **Stuck-open thermostat signature (AR for the monitor, UA for economy):** slow or incomplete warm-up (stays under about 79 C after a long drive), P0125/P0128, extended open loop, weak cabin heat in cold weather. The fuel-economy cost has no source here; it is probably modest (a few percent) and is judgement. Closed-loop entry timing is a PCM internal; our PIDs give "fuel system status" (open vs closed loop) to watch for.

## 4. Ignition and misfire

Ford's misfire monitor counts events in 200-rev and 1000-rev windows, with a catalyst-damage threshold from 40 % at idle to 4 % at high load and an emissions threshold of 1-2 % (MC). A flashing MIL means the catalyst-damage threshold was exceeded; our adapter reports MIL only on or off, so the user must say whether it flashed. The monitor is idle until crank-profile learning is complete, and is suspended in closed-throttle decel and heavy tip-in (MC). Mode 06 TIDs 50, 53 (per cylinder), 54, 55, 56 exist; Ford lists the units as percent or events but the conversion factors and min/max byte layout come from paywalled SAE J1979, so **scaling is unverified: show raw**.

**Cam synchroniser (CR):** the 3.0L Vulcan has a camshaft synchroniser (distributor-like unit holding the cam sensor). Owners and vendors report a chirp near the firewall, P0340/P1336-type codes, stalling, rough running and no-start when it fails. A Ford TSB for 2000-2003 Ranger 3.0L (buck/jerk/miss above 3000 rpm, no codes) was cited in a search summary; it was not opened, so it counts as CR until the bulletin text is found. Crank sensor loss usually means abrupt stall and no-start with no rpm signal (generic, UA for this truck); the adapter would show rpm dropping to zero instantly versus a gradual stumble.

## 5. Electrical (Problem A)

**Resting voltage vs state of charge (AR, Discover Battery, flooded, 80 F, rested):** 12.65 V = 100 %, 12.45 V = 75 %, 12.24 V = 50 %, 12.06 V = 25 %, 11.89 V = discharged. AA1Car (CR) gives 12.6 full, 12.45 = 75 %, about 12.2 = 40 %. Battery makers disagree by about 0.05 V and none states the rest time (several hours is typical guidance). Measured at the OBD port the reading includes a fuse and wiring and a possible key-on load, so the repo's 12.0 V rule (RD-ELEC-003) is about "25-40 %" and is judgement.

**Charging (AR, CR):** 13.5-14.5 V running in trade sources; Ford's no-load test is 13.0-15.0 V at 2000 rpm measured at the alternator output (2004 Escape 3.0L page read; Ranger page via repo research). Regulator is internal and not PCM controlled (repo research). Alternator rating on this truck is 95, 110 or 130 A depending on options (CR parts listings); read the label. 

**Battery:** the 2004 Ranger 3.0L battery is group 59, 590 CCA per Interstate MT-59 and Firestone (CR); a Ford parts retailer also lists BXT-65-650 (group 65, 650 CCA), so retail fitment guides conflict. Read the installed battery's label. Half of 590 CCA is 295 A.

**Load test (AR):** battery fully charged (rest at 75 % or more), apply half of CCA for 15 s, voltage must stay at or above 9.6 V at about 70 F (Discover; Tire Review). One source quotes 9.7 V; temperature correction is about 0.1 V per 10 F colder (CR). The BCI manual itself was not read. **9.6 V cranking minimum** is the same number carried to the cranking test and is a rule of thumb (judgement), not a Ranger spec.

**Voltage drop (CR, Fluke):** positive side about 0.3 V, ground side about 0.2 V or less, total 0.2-0.5 V while cranking with current flowing; AA1Car says under 0.1 V across a connection is good and over 0.4 V is bad. Note the 0.5 V figure is a total; no source gives it as a ground-only limit. A Hino bulletin quotes the physics: 200 A through an added 0.01 ohm costs 2 V. **Starter draw:** no Ranger figure found (UA); generic guidance: high current with low voltage means starter or engine drag, low current with low voltage means battery or connections. **Parasitic draw:** under 50 mA is the common figure (Snap-on, an NHTSA bulletin), Ford Ranger text says under 0.050 A (repo research); wait about 30 min for modules to sleep, measure in series at the negative cable; 70-85 mA is accepted by some makers.

**What an OBD adapter cannot do:** it reads voltage at pin 16 at about 1 Hz, 0.1 V resolution, about 2 % error (MC, ELM327 data sheet). It cannot see the cranking minimum (a dip lasts about 100 ms), cannot separate a poor terminal from a poor battery (both lower the reading), cannot measure parasitic draw, and cannot show corrosion. It can show a resting voltage (while parked), a running voltage, sudden dips, and whether the link dropped.

| Cause | What OBD telemetry may show | What needs an external logger | Manual test |
|---|---|---|---|
| Low state of charge | Low resting volts at key-on; recovers while running | Slow-trend logger over days | Rested meter reading at the posts; charge and retest |
| Degraded battery | Normal resting volts after charge, but fast fall after a start | Cranking-volts logger at 1 kHz | Load test (half CCA, 15 s, 9.6 V) |
| Terminal corrosion | Possibly resting volts fine but intermittent dips at start; same dips recurring | Dip depth at posts vs at starter | Visual check; voltage drop across each clamp |
| Loose connection | Sudden dips, link or power loss, reset readiness | Same | Wiggle test; drop test |
| Ground resistance | Lower voltage under load; odd gauge behaviour | Drop across ground cable | Ground-side drop under cranking (about 0.2 V) |
| Starter circuit fault | Little (voltage may sag only for 1-2 s) | Amps and volts during crank | Current draw, cable drop, starter test |
| Alternator fault | Running volts at or below rest (RD-ELEC-007), low (RD-ELEC-001), or high | Ripple scope | Voltage at idle and 2000 rpm; no-load output |
| Communication interruption | Link drops without a voltage change; RD-COMM findings | Bus waveform | Reseat adapter, check pin 16 and ground |

## 6. Fuel expenditure (Problem B): spend, not mpg

**Safety first:** a fuel smell, a wet area under the truck, or a leak is a safety issue (fire risk). Stop driving and have it inspected. No OBD signal can detect an external fuel leak.

**What explains a spend increase, and where it appears**

| Cause | Visible in OBD telemetry | Visible in fill-up records |
|---|---|---|
| More distance | Odometer or speed integration | More miles between fills; same mpg |
| Higher price | None | Price per gallon rises; gallons same |
| Idling | Long rpm > 0 with speed 0 | Gallons high for few miles |
| Short trips, cold starts | Many short sessions, ECT never warm | mpg drops; many partial fills |
| Thermostat stuck open | ECT below about 79 C, P0125/P0128 | Modest mpg drop, worse in winter |
| MAF or O2 fault | Trim far from zero, odd O2 | mpg drop, rough running |
| Misfire | P03xx, MIL, rough idle | mpg drop |
| Fuel delivery / leak | Rich trim (if injector leak), no signal for external leak | Gallons with no matching miles; smell |
| Brake drag, 4WD binding, low tyres | Speed vs rpm/load mismatch (weak) | mpg drop, tyre wear |
| A/C use | Not visible (no A/C PID) | Slight mpg drop in summer |

**Reference (AR/CR):** EPA about 15 city / 19 highway / 17 combined mpg for the 4WD 3.0L manual (a California state site mirror; fueleconomy.gov was unreachable; the automatic row was not obtained). Idle burn for a 3 L engine about 0.48 gal/h in one Argonne worksheet figure; other Argonne/DOE sources give lower values (0.16-0.2 gal/h for 2.0 L engines), so use 0.25-0.5 gal/h as an illustrative range (judgement). Price series: EIA weekly US regular gasoline (https://www.eia.gov/petroleum/gasdiesel/ ; FRED GASREGW); I did not open the live data, search snippets suggested roughly 3 to 4.5 USD/gal in 2026.

**Illustrative arithmetic (assumptions are mine, UA):** price 3.50 USD/gal.
- 50 USD / 3.50 = 14.3 gal/month; 300 USD / 3.50 = 85.7 gal/month; extra = 71.4 gal.
- At 17 mpg: 14.3 gal covers 243 miles; 85.7 gal would cover 1,457 miles (about 48 miles per day) with no change in the truck.
- Same 243 miles on 85.7 gal would be 2.8 mpg, which is not a plausible engine fault for a running truck.
- Extra 71.4 gal as idling at 0.48 gal/h is 149 h/month (about 5 h/day); at 0.25 gal/h it is 286 h.
- Price alone: moving from 3.00 to 4.50 USD is 1.5x. A 10-30 % mpg loss from a mild fault is 1.1-1.4x. Both together give about 2.1x at most, well short of 6x.
So a 6x rise is **not** explained by a mild engine fault; at least about 3x must come from mileage, idling, a fuel leak, or the records themselves (more than one vehicle on the card, a second person, gift cards, bigger fills, a mistake in the log). Check the fill-up records for gallons, price and odometer before looking at the engine.

## 7. Common 3.0L failure patterns (patterns to check, not diagnoses; all CR unless noted)

Camshaft synchroniser wear (above). Intake manifold or gasket vacuum leaks and PCV hose cracks causing lean trim at idle. EGR passage clogging or DPFE sensor/hose faults (P0401 family). Fuel-pump relay or inertia switch causing no-start (inertia switch resets by button; trucks often have it in the cab or behind trim). Coolant leaks at the water pump or hoses. Upstream O2 sensor aging (slow response, P0133). Catalyst efficiency codes (P0420/P0430) after misfire or rich running. ABS wheel-speed sensor or reluctor faults (ABS light, cruise or 4x4 behaviour). 4WD vacuum or shift-motor faults. Automatic transmission wear. No TSB or recall for any of these was opened; a TSB for 2000-2003 buck/jerk with no codes was cited in a search summary only. The recall pass belongs to the other researcher.

## 8. Transmission, transfer case, ABS

Read-only Mode 01/03/07 gives: stored and pending PCM codes, vehicle speed, rpm, throttle, load, and whether a code is related to the transmission (the PCM controls shifting). A speed-vs-rpm ratio check can reveal torque converter slip or the wrong gear (judgement; needs gear not shown). It cannot show line pressure, clutch slip counts, fluid temperature or transfer case state, none of which are standard PIDs. ABS and 4WD modules sit on separate networks, so their codes and wheel speeds are not visible; vehicle speed on the PCM is one number from one source. Mode 22 would show more but is forbidden.

## Open questions needing the physical truck

1. Does the truck answer J1850 PWM and which PIDs does the bitmap list (PID 0x13 pattern, 0x46, 0x42)?
2. Real request rate, whether a 100 ms gap helps, and whether the PCM drops out during cranking.
3. Is a second module visible, are pins 6/14 or 7/15 populated, and what modules does the truck actually have (4x4, ABS, GEM)?
4. Alternator label rating, battery group size and CCA label, and the battery date code.
5. Actual thermostat part number and temperature; cooling fan type (clutch or electric) and when it engages.
6. Real hot-idle MAF, load, trims and O2 behaviour vs Ford's typical values (Park/Neutral, warm).
7. Which misfire system (low or high data rate) and what Mode 06 scaling the PCM reports.
8. Is there any parasitic draw (needs an ammeter), a cranking-voltage log at the battery, and the voltage drops across cables and grounds?
9. Which fill-up records exist (gallons, price, odometer) and whether more than one vehicle uses the same card.
10. The Ranger 2004 manual section 418-00 (network) and any thermostat/fan service procedures.

## Sources

| Id | Source and URL | Accessed | Note |
|---|---|---|---|
| S1 | Ford 2004 MY OBD System Operation Summary OBDSM404, https://www.fordtechservice.dealerconnection.com/vdirs/diagnostics/pdf/OBDSM404.pdf | 2026-12-14 | Full text extracted, 98 pp; columns scrambled |
| S2 | Discover Battery, state of charge, https://discoverbattery.com/support/learning-center/learning-center-articles/how-can-i-measure-my-batterys-state-of-charge | 2026-12-14 | |
| S3 | Discover Battery, load test, https://discoverbattery.com/support/learning-center/battery-101/load-testing-your-battery | 2026-12-14 | |
| S4 | AA1Car charging article, https://www.aa1car.com/library/2003/us20310.htm | 2026-12-14 | |
| S5 | Fluke starter voltage drop, https://www.fluke.com/en-us/learn/blog/digital-multimeters/how-to-check-starter-circuit-voltage-drop-with-a-multimeter | 2026-12-14 | |
| S6 | AA1Car fuel trim, https://www.aa1car.com/library/what_is_fuel_trim.htm | 2026-12-14 | |
| S7 | AA1Car O2 sensors, https://www.aa1car.com/library/o2sensor.htm | 2026-12-14 | |
| S8 | Argonne idling worksheet (via search summary), https://webarchive.library.unt.edu/web/20130218071111/http://www.transportation.anl.gov/pdfs/idling_worksheet_light-duty.pdf | 2026-12-14 | Not opened |
| S9 | Drive Clean California, 2004 Ranger 4WD mpg, https://driveclean.ca.gov/taxonomy/term/36148?page=2 | 2026-12-14 | Search summary only |
| S10 | Interstate MT-59 for Ranger V6, https://www.interstatebatteries.com/products/mt-59/2002-ford-ranger-v630l-standard | 2026-12-14 | Search summary only |
| S11 | Firestone 2004 Ranger battery, https://www.firestonecompleteautocare.com/maintain/batteries/vehicle/ford/ranger/2004/ | 2026-12-14 | Search summary only |
| S12 | OBD connector pin map, https://obdtester.com/obd2_connector ; SAE J1962 https://saemobilus.sae.org/content/j1962_201607 | 2026-12-14 | J1962 paywalled |
| S13 | 2004 Escape 3.0L alternator spec, https://manuals.autorepairshq.com/Ford%20Truck/2004/Escape%20AWD%20V6-3.0L%20VIN%201/Repair%20and%20Diagnosis/Specifications/Electrical%20Specifications/Charging%20System/Alternator/ | 2026-12-14 | Search summary |
| S14 | The Ranger Station alternator page, https://www.therangerstation.com/tech/ford-ranger-alternators/ | 2026-12-14 | Listed, not read |
| S15 | Snap-on parasitic draw, https://www.snapon.com/EN/UK/Diagnostics/News-Centre/technical-focus/Parasitic-Draw-Diagnosis ; NHTSA bulletins MC-10130766, MC-11024869 | 2026-12-14 | Search summary |
| S16 | Battery load test pages, https://www.tirereview.com/the-ins-and-outs-of-battery-testing-and-service/ ; https://www.constructionequipment.com/how-test-starting-system | 2026-12-14 | Search summary |
| S17 | Ranger Station forum 2004 computer question, https://www.therangerstation.com/forums/threads/2004-ranger-computer-question.191711 | 2026-12-14 | Forum, unverified |
| S18 | Synchroniser threads, https://www.ford-trucks.com/forums/202004-camshaft-sensor-synchronizer-replacement-8.html | 2026-12-14 | Forum, TSB not opened |
| S19 | Bank/sensor location threads, https://www.ford-trucks.com/forums/287482-ho2s-11-sensor.html | 2026-12-14 | Forum |
| S20 | EIA gasoline price series, https://www.eia.gov/petroleum/gasdiesel/ ; https://fred.stlouisfed.org/series/GASREGW/ | 2026-12-14 | Values not verified |
| S21 | ELM327 data sheet, https://www.scantool.net/scantool/downloads/103/elm327dsh.pdf | repo pass | |
| S22 | Ford Ranger service-manual pages (thermostat, reference values, alternator, battery), via repo research | 2026-12-11 | Not re-read today |
| S23 | Motor Magazine fuel trim, https://www.motor.com/magazine/pdfs/102003_05.pdf | repo pass | Not re-read |
| S24 | Motorad 192 F thermostat listing (3.0L Ranger), via search | 2026-12-14 | Vendor |
