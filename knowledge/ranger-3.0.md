# 2004 Ford Ranger 3.0L knowledge cards

Reference text for search. Each card is a `##` section with four fields. `evidence_class` is one of MANUFACTURER-CONFIRMED,
AUTHORITATIVE-RESEARCH, COMMUNITY-REPORTED, UNVERIFIED-ASSUMPTION. Nothing here was checked on a real truck, and nothing is a
diagnosis. Written in our own words from docs/research/ (RANGER-3.0-VULCAN-SPECS.md, RANGER-3.0-DIAGNOSTICS.md,
RANGER-RECALLS-TSBS-FUELECONOMY.md, ranger-3.0-reference.yaml).

## Engine: 3.0L Vulcan V6 basics
- fact: 60 degree V6, pushrod, 2 valves per cylinder, cast iron block, 182 cu in (3.0 L). Firing order 1-4-2-5-3-6. EDIS distributorless ignition with three coil packs. Regular unleaded 87 octane; the owner guide forbids methanol and says nothing about E85. Base timing 10 degrees BTDC, not adjustable.
- evidence_class: MANUFACTURER-CONFIRMED for displacement, firing order, fuel and EDIS; AUTHORITATIVE-RESEARCH for the rest
- source: Ford 2004 Ranger owner guide engine data; Wikipedia Ford Vulcan engine; docs/research/RANGER-3.0-VULCAN-SPECS.md section 2
- applies_to: 2004 Ranger with a 3.0L Vulcan (VIN 8th character U)
- limits: Compression ratio, horsepower and cylinder numbering have conflicting sources (compression 9.3 or 9.5 or 9.7; 148 or 154 hp). Do not use a single value. Which engine a given truck has is owner-reported unless the PCM or the label confirms it.

## Engine: VIN character U versus V
- fact: NHTSA vPIC decodes VIN 8th character U as the 3.0L gasoline V6 and V as the 3.0L flex-fuel version (E85 secondary fuel). The EPA vehicle file has no 2004 Ranger flex-fuel row, so V is not confirmed as built for this body style.
- evidence_class: COMMUNITY-REPORTED for the flex-fuel variant; AUTHORITATIVE-RESEARCH for U
- source: NHTSA vPIC pattern decoding; fueleconomy.gov vehicle file (Internet Archive snapshot 2026-11-29); docs/research/RANGER-3.0-VULCAN-SPECS.md 2.7
- applies_to: 2004 Ranger 3.0L
- limits: A decode is a pattern, not proof a combination was built. Read the flex-fuel label near the fuel door and the engine label. Never put a VIN into this project.

## Transmission: code D is a five-speed automatic
- fact: Ford's owner guide table decodes transmission code D as the 5R44E five-speed automatic, J as 5R55E and M as a five-speed manual. A community door-label table that lists D as 5R55E is wrong for D. The 5R44E fluid is MERCON V (do not mix with MERCON); 4x4 3.0L or 4.0L automatic dry fill is about 9.8 L, set by the dipstick.
- evidence_class: MANUFACTURER-CONFIRMED
- source: Ford 2004 Ranger owner guide, transmission code designations and refill capacity tables
- applies_to: 2004 Ranger with transmission code D on the door label
- limits: The pairing of the 5R44E with the 3.0L engine is community-reported. Check the identification tag on the transmission case for a truck.

## Fluids and capacities (3.0L, 4x4)
- fact: Engine oil SAE 5W-20, 4.3 L (4.5 qt) with filter. Coolant Motorcraft Premium Gold (yellow) at 50/50, about 14.0 L automatic or 14.3 L manual. Transfer case Motorcraft MERCON ATF about 1.2 L. Rear axle SAE 80W-90, about 2.4 to 2.5 L, and a Traction-Lok axle needs friction modifier on a full refill. Brake and clutch fluid DOT 3. Power steering MERCON ATF. Fuel tank 64.4 L (17 gal) on the regular cab short bed.
- evidence_class: MANUFACTURER-CONFIRMED
- source: Ford 2004 Ranger owner guide refill capacities and lubricant specifications; docs/research/RANGER-3.0-VULCAN-SPECS.md section 3
- applies_to: 2004 Ranger 3.0L 4x4
- limits: Capacities are approximate dry fills; set levels by dipstick, plug or the reservoir mark. The front axle volume differs between sources (1.7 L versus 1.54 L); fill to the hole. The Ford scheduled maintenance guide itself was not retrieved, so service intervals are indicative only. The VECI label governs spark plug gap.

## Hot idle reference values
- fact: Ford's typical 3.0L hot idle in Park or Neutral is 880 to 920 rpm with an automatic and 800 to 830 rpm with a manual. MAF about 3.7 to 4.8 g/s and calculated load about 17 to 21 percent at hot idle. At 2500 rpm: MAF 11.5 to 13 g/s (automatic) or 13 to 17.5 (manual), load 27 to 30 percent (automatic) or 24 to 27 (manual).
- evidence_class: AUTHORITATIVE-RESEARCH
- source: Ford 2004 Ranger typical diagnostic reference values (hosted service-manual copy), carried by docs/research/VEHICLE-COMPATIBILITY.md section 5
- applies_to: 2004 Ranger 3.0L, warm, Park or Neutral
- limits: Ford says typical values may vary by plus or minus 20 percent. They are typical values, not pass or fail limits. The values were transcribed from a page that is mostly images; verify against a second copy.

## Fuel trim interpretation
- fact: Short-term trim reacts quickly; long-term trim is the learned correction. Positive trim means the PCM is adding fuel (lean condition), negative means removing fuel (rich). Ford's typical hot-idle ranges are about plus or minus 10 percent short-term and plus or minus 20 percent long-term. Ford's lean-fault monitor looks for long-term trim above about +25 percent together with short-term above +5 percent. Trade guidance: long-term trim near 10 percent or more deserves a look. If trim is high at idle and falls toward normal at 1500 to 2000 rpm, unmetered air (a vacuum leak) is the pattern; if it stays high, fuel delivery or the airflow sensor is.
- evidence_class: MANUFACTURER-CONFIRMED for the fault monitor numbers; COMMUNITY-REPORTED for the trade rules
- source: Ford OBD system operation summary OBDSM404 (2004); AA1Car fuel trim article; docs/research/ranger-3.0-reference.yaml REF-FUEL-001 to REF-FUEL-007
- applies_to: Ford 2004 gasoline engines in closed loop
- limits: The Ford numbers are "typical" and not Ranger specific. The rpm sweep needs a live test. A pattern ranks causes; it does not diagnose. On a V6, bank 1 is reported to be the passenger-side bank (forum reports; confirm on the truck).

## Thermostat and coolant temperature
- fact: The 3.0L thermostat starts to open at about 90 C (194 F) and is fully open in about 97 to 106 C. The thermostat monitor expects coolant to reach about 79 C (175 F) under steady driving; failing to do so sets P0125 or P0128 and fits a stuck-open thermostat. A stuck-open thermostat gives slow warm-up, a weak heater in cold weather and longer open-loop fuelling. No Ford overheat warning temperature or fan-on temperature was found for the 3.0L; the 2.3L has a heated thermostat near 104 C, which does not apply to a V6.
- evidence_class: AUTHORITATIVE-RESEARCH for the thermostat range; MANUFACTURER-CONFIRMED for the monitor; UNVERIFIED-ASSUMPTION for any overheat limit
- source: Ford 2004 Ranger service manual thermostat specifications (printed with a typo, 197-106); Ford OBDSM404; docs/research/ranger-3.0-reference.yaml REF-COOL-001 to REF-COOL-007
- applies_to: 2004 Ranger 3.0L and 4.0L
- limits: The 97 to 106 C range is the thermostat's regulating range, not a warning limit. The rule thresholds above it are judgement. The fuel cost of a stuck-open thermostat has no source here.

## Electrical: battery voltage and state of charge
- fact: A rested flooded battery at about 26.7 C (80 F) reads about 12.65 V at 100 percent, 12.45 V at 75, 12.24 V at 50, 12.06 V at 25 and 11.89 V discharged. Makers differ by about 0.05 V and cold lowers the readings. Several hours of rest with no load or charger are typical guidance.
- evidence_class: AUTHORITATIVE-RESEARCH
- source: Discover Battery state-of-charge article (battery maker); docs/research/ranger-3.0-reference.yaml REF-ELEC-001
- applies_to: Flooded 12 V starting batteries, measured at the battery posts
- limits: An OBD adapter reads OBD pin 16 behind a fuse, with about 2 percent typical error and 0.1 V resolution. That is not battery terminal voltage and cannot show state of charge, battery health or corrosion.

## Electrical: charging, load test and voltage drop
- fact: Ford's no-load charging check is 13.0 to 15.0 V at 2000 rpm measured at the generator; the regulator is inside the generator and not PCM controlled. A battery load test applies half the rated CCA for 15 seconds on a fully charged battery at about 21 C (70 F) and the voltage must stay at or above 9.6 V (590 CCA battery: 295 A). Published voltage-drop guidance while cranking: about 0.3 V or less on the positive side, about 0.2 V or less on the ground side, under 0.1 V good and over 0.4 V high across one connection. Parasitic draw with the modules asleep is commonly under 50 mA.
- evidence_class: AUTHORITATIVE-RESEARCH for charging and load test; COMMUNITY-REPORTED for the voltage-drop and 9.6 V cranking figures
- source: Ford electrical specifications (Escape 3.0L page read, Ranger page via earlier research); Discover Battery load test article; Fluke and AA1Car articles; docs/research/ranger-3.0-reference.yaml REF-ELEC-003, 006, 008 to 012, 014
- applies_to: 12 V starting systems; Ranger 3.0L for the charging figure
- limits: The voltage-drop and 9.6 V cranking values are generic rules of thumb, not Ranger specifications (judgement). The Ranger starter current spec was not found. Retail guides disagree on the battery group (59 at 590 CCA, or 65 at 650 CCA): read the label on the installed battery.

## Recall pointers: check by VIN locally
- fact: NHTSA lists 12 records for model year 2004 Ranger. Notable: Ford 04S19 (NHTSA 04V331, frame flange and fuel tank, certain trucks); 17S42 (NHTSA 17V787 driver and 17V788 passenger frontal air bag inflators, owners advised not to drive until repaired, Rangers built 2003-03-24 to 2006-05-04); 21S05 (21V076 and 21V081, replacement inflators); 23S08 (23V125 and 23V306, replacement passenger inflator); 11C18 (11V352, multifunction switch, service parts).
- evidence_class: AUTHORITATIVE-RESEARCH
- source: NHTSA recalls API (accessed 2026-12-14); docs/research/RANGER-RECALLS-TSBS-FUELECONOMY.md section 1
- applies_to: Only the vehicles within each recall's own scope, which only a VIN lookup can establish
- limits: This card does not say any recall applies to your truck. Check by VIN on Ford's owner recall page and NHTSA's lookup, locally, in a browser. Never enter a VIN into this project. Record only the date and result.

## Technical service bulletin pointers
- fact: A third-party summary of NHTSA's bulletin records lists, among others, 3.0L items: 05263 (misfire codes P0300 to P0306), 0415 and 17234 (oil leaks), 17227 (belt noise); and engine items 17771 (surge in the first minutes after a cold start), 18346 and 18364 (hard start or flooding when cold), 04174 (lean codes). No bulletin about a no-crank or no-start condition was listed.
- evidence_class: COMMUNITY-REPORTED
- source: carcomplaints.com 2004 Ranger TSB list (re-presents NHTSA records); docs/research/RANGER-RECALLS-TSBS-FUELECONOMY.md section 2
- applies_to: Titles only; applicability to a given truck is not assessed
- limits: Only titles were read. A bulletin's existence does not mean a truck needs it, and the absence of a listing does not rule a fault out.

## EPA fuel economy for context
- fact: EPA ratings for the 2004 Ranger 4WD 3.0L: fueleconomy.gov ID 20054 (automatic 5-speed, lock-up) 15 city, 18 highway, 16 combined; ID 20055 (manual 5-speed) 15, 19, 17. The EPA file shows no flex-fuel row.
- evidence_class: AUTHORITATIVE-RESEARCH
- source: fueleconomy.gov vehicles.csv (Internet Archive snapshot 2026-11-29); docs/research/RANGER-RECALLS-TSBS-FUELECONOMY.md section 4
- applies_to: 2004 Ranger 4WD 3.0L; match the automatic or manual row to the truck
- limits: Old-method lab ratings. Real economy differs, and the app must not alert on them.

## Failure pattern to check: camshaft synchroniser
- fact: The camshaft position sensor sits in a synchroniser at the rear of the block. Owners report wear causing misfire, hesitation or a cam and crank sync code (P1336) on the Vulcan family. One forum post cites a bulletin for 2000 to 2003 trucks with no code; it was not opened.
- evidence_class: COMMUNITY-REPORTED
- source: The Ranger Station camshaft position sensor page; forum threads; docs/research/ranger-3.0-reference.yaml REF-MISF-006 and REF-MISF-007
- applies_to: 3.0L Ranger, reported most for 2000 to 2003
- limits: A pattern to check, never a diagnosis. Whether the 2004 truck is affected is unknown.

## Failure patterns to check: intake leaks, EGR, sensors, fuel pump relay
- fact: Owners and trade sources report these patterns on the 3.0L: intake manifold gasket or hose vacuum leaks (lean trim at idle that eases at higher rpm); EGR passage clogging or EGR pressure sensor and hose faults (P0401 family); ageing upstream oxygen sensors (slow response, P0133); catalyst efficiency codes (P0420 and P0430) after misfire or rich running; water pump or hose coolant leaks; a tripped fuel pump inertia switch or a bad fuel pump relay causing no-start.
- evidence_class: COMMUNITY-REPORTED
- source: docs/research/RANGER-3.0-DIAGNOSTICS.md section 7 (trade and forum sources, no bulletin opened)
- applies_to: 3.0L Ranger, all years in the family
- limits: Each item is something to check, never a diagnosis and not a statement of how common it is. Resetting an inertia switch is a person's action after checking for a fuel leak and smell first.

## Network: what the OBD adapter can reach
- fact: Only the PCM answers generic OBD-II on the 2004 Ranger, over SAE J1850 PWM (41.6 kbps) on connector pins 2 and 10. The airbag, ABS, 4WD and smart junction modules are described as ISO 9141 on pin 7, readable only with a scan tool. The instrument cluster is described as on CAN (pins 6 and 14) by one service-manual mirror only, which is unconfirmed. This app sends nothing to those modules.
- evidence_class: AUTHORITATIVE-RESEARCH for the PCM; UNVERIFIED-ASSUMPTION for the cluster network
- source: docs/research/VEHICLE-COMPATIBILITY.md section 2; docs/research/PROTOCOL-ANALYSIS.md
- applies_to: 2004 Ranger
- limits: Not tested on a real truck. The live support bitmap overrides this card. A populated connector pin does not prove an active network.
