# 2004 Ford Ranger Edge 4x4, 3.0L Vulcan V6: sourced reference

Access date for every source: 2026-12-14. Companion files: [RANGER-RECALLS-TSBS-FUELECONOMY.md](RANGER-RECALLS-TSBS-FUELECONOMY.md) and the data file [ranger-3.0-specs.yaml](ranger-3.0-specs.yaml). Builds on [VEHICLE-COMPATIBILITY.md](VEHICLE-COMPATIBILITY.md); read its conflicts table first.

**Evidence-quality summary.** The strongest source is Ford's own 2004 Ranger Owner Guide (3rd printing). Two copies were downloaded from different hosts and are byte-identical (same SHA-256), so the file is stable. It is MANUFACTURER-CONFIRMED for the transmission-code table, firing order, fuel grade, Motorcraft part numbers, fluid names and Ford specification numbers, and refill capacities. It does not contain a maintenance schedule (that lives in a separate Scheduled Maintenance Guide, not retrieved), axle-code or paint-code tables, or any E85 text. Most engine and service figures beyond that come from the factory service manual text as copied on charm.li, an unofficial mirror (I call this "FSM mirror"). It is Ford text but unverified hosting, so it is AUTHORITATIVE-RESEARCH at best. Where the FSM mirror disagrees with the owner-reported labels (spark plug gap, A/C charge) the label governs for this truck and the disagreement is listed. Community pages (TheRangerStation, "TRS") fill gaps such as the axle-code decode and are COMMUNITY-REPORTED. Nothing here has been tested on a real truck. Owner-reported label values were not independently verified.

Evidence classes: MANUFACTURER-CONFIRMED, OWNER-REPORTED, AUTHORITATIVE-RESEARCH, COMMUNITY-REPORTED, UNVERIFIED. Facts are summarised, not copied. Torque specifications were deliberately not recorded (safety-relevant, and the only source is the FSM mirror).

Source keys used below:

| Key | Source | URL |
|---|---|---|
| OG | Ford 2004 Ranger Owner Guide, 3rd printing (same file from two hosts) | https://www.therangerstation.com/resources/manuals/2004_ford_ranger_owners_manual.pdf ; https://web.archive.org/web/20141222123517id_/http://www.fordservicecontent.com:80/Ford_Content/catalog/owner_guides/04ranog3e.pdf |
| FSM | Ford factory service manual text via charm.li, 2004 Ranger 4WD V6-3.0L VIN U | https://charm.li/Ford/2004/Ranger%204WD%20V6-3.0L%20VIN%20U/Repair%20and%20Diagnosis/ |
| VPIC | NHTSA vPIC decoder (wildcard VIN patterns only, no real VIN) | https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/ |
| TRS | TheRangerStation tech pages | https://www.therangerstation.com/?p=394 ; https://www.therangerstation.com/?p=538 ; https://www.therangerstation.com/tech/ford-7-5-8-8-inch-axle-tag-door-codes/ |
| BCI | Battery Council International group sizes | https://batterycouncil.org/wp-content/uploads/2023/10/BCI-Group-Sizes.pdf |
| EPA | EPA family naming pages (Jan 2025 and Jan 2021 snapshots) | https://19january2025snapshot.epa.gov/ve-certification/light-duty-vehicles-family-naming-conventions |

## 1. Decoding the door and under-hood label codes

### 1.1 Transmission code D: 5R44E five-speed automatic (high confidence)

| Item | Finding | Class |
|---|---|---|
| Ford decode | OG page 239 ("Transmission/transaxle code designations", truck application) lists D as "Automatic 5-speed overdrive (5R44E)". Other truck codes: J = 5R55E, R = 5R55S, T = 4R44E, M = 5-speed manual (AKK), C, W, G manuals | MANUFACTURER-CONFIRMED |
| Layout quirk | In the printed table, D and R sit visually under the "Electric" heading, below H = one-speed electric. They are clearly automatics by description, so this reads as a layout slip, not a meaning change | AUTHORITATIVE-RESEARCH (my reading) |
| Pairing | 5R44E goes with the 2.3L and 3.0L Ranger; 5R55E with the 4.0L. Source is community only | COMMUNITY-REPORTED ([TRS automatics page](https://www.therangerstation.com/?p=415), [Explorer forum thread](https://www.explorerforum.com/forums/threads/difference-between-5r55e-and-5r44e.248317/post-2234233)) |
| Cross-checks | OG lubricant table names the 5R44E and 5R55E (MERCON V). EPA lists a 3.0L 4WD "Automatic 5-spd" (ID 20054) | MANUFACTURER-CONFIRMED, AUTHORITATIVE-RESEARCH |

**Correction to a community source.** TRS's door-label table lists D as 5R55E. Ford's own table says D is 5R44E and J is 5R55E, so TRS is wrong for D (TRS itself notes the 5R44E row is missing). TRS also gives R = 5R55W where Ford prints 5R55S. This is not a conflict with the repo: [VEHICLE-COMPATIBILITY.md](VEHICLE-COMPATIBILITY.md) already says D = 5R44E (medium); this document raises it to high. The one physical check left is the identification tag on the transmission case.

### 1.2 Axle code R7: limited-slip 8.8 inch, 4.10 ratio, 2,750 lb rating (medium confidence)

| Item | Finding | Class |
|---|---|---|
| Decode | TRS Ranger axle table row: "R7 L/S 8.8 in, 2750, 4.10" (limited slip, 8.8 inch, 2,750 lb capacity, 4.10 ratio). TRS gives no year range for R7 | COMMUNITY-REPORTED |
| Corroboration | The owner-reported rear GAWR (2,750 lb) equals the 2750 figure in that row. That fits but does not make it Ford-confirmed | OWNER-REPORTED + COMMUNITY-REPORTED |
| Ford side | No Ford table decoding axle codes was found. OG has a "Traction-Lok axle (if equipped)" section and refill rules for Traction-Lok (see 3.3), so limited slip was offered. The FSM mirror lists Ford 7.5 in, 8.8 in and 8.8 in high-torque rear axles and a Dana 35 front axle | MANUFACTURER-CONFIRMED (existence only), AUTHORITATIVE-RESEARCH |
| Candidates not chosen | Numeric codes in the same TRS table are open differentials; letter-prefixed codes (F, K, R) are limited slip. Only R7 matches the 2,750 lb rear rating | COMMUNITY-REPORTED |

Why it matters for the app: a limited-slip axle needs friction modifier on a full refill (3.3). Physical check: axle tag under a differential cover bolt, and whether the rear end locks one wheel when jacked.

### 1.3 Paint code E4

TRS paint list: E4 = "Vermilion Red" (COMMUNITY-REPORTED). No Ford paint table was found in the owner guide.

### 1.4 VIN position 8 = U (3.0L gasoline)

| Item | Finding | Class |
|---|---|---|
| U | vPIC decodes position 8 = U as 3.0 L V6, gasoline, EFI. Wildcard patterns for regular-cab 4x4 return "4WD", 3.0 L, 148 hp | AUTHORITATIVE-RESEARCH |
| V | vPIC decodes V as 3.0 L, EFI-FFV, secondary fuel ethanol (E85). See section 2.7 | AUTHORITATIVE-RESEARCH |
| Position 10 | 4 = model year 2004 (EPA and VIN convention; also used by vPIC) | AUTHORITATIVE-RESEARCH |
| Position 4 and GVWR | vPIC maps a GVWR of 5,001-6,000 lb to class 1D (VIN position 4 letter Z) and 4,001-5,000 lb to class 1C (Y). A 5,040 lb rating therefore falls in 1D | AUTHORITATIVE-RESEARCH |
| Positions 5-7 | vPIC patterns: R10 = regular cab 4x2, R11 = regular cab 4x4, R14 = SuperCab 4x2, R15 = SuperCab 4x4 | AUTHORITATIVE-RESEARCH |
| Positions 3 / 11 / 12-17 | Not researched. Do not infer plant or trim from them | UNVERIFIED |

vPIC decodes patterns, not built combinations. Trim (Edge) is not carried in the VIN decode; vPIC returned no trim. Edge 4x4 regular cab 3.0L is listed by a trade database ([Autoblog 2004 Ranger Edge 3.0L 4x4 regular cab](https://www.autoblog.com/buy/2004-Ford-Ranger-Edge_3.0L_Standard__2dr_4x4_Regular_Cab_Styleside_5.75_ft._box_111.6_in._WB/specs/), wheelbase 111.6 in), COMMUNITY-REPORTED. This is consistent with the owner's 112 in wheelbase: OG lists the regular cab short-wheelbase at 111.4 in (2,831 mm) and long wheelbase at 117.4 in. So the truck is a regular cab short wheelbase.

### 1.5 Engine family and EVAP family codes

| Label code format (the owner's actual values are kept in the local overlay file) | Reading | Class |
|---|---|---|
| Engine family code (12-character EPA format) | 12 characters. Position 1 "4" = model year 2004 (EPA table). Positions 6-9 "03.0" = 3.0 L displacement (EPA format). Position 5 "T" is the light-duty-truck sector code in the older EPA format (the Jan 2025 snapshot shows V for light-duty cars; the Nov 2026 page uses J for the merged sector). Positions 2-4 "FMX" would be the manufacturer code; the EPA page that maps it was not read. Positions 10-12 "2KA" are free manufacturer characters | AUTHORITATIVE-RESEARCH for format; Ford = FMX UNVERIFIED |
| EVAP family code | The same pages do not cover this layout. Left undecoded | UNVERIFIED |
| Tier 2 Bin 9 / California ULEV, OBD-II, TWC, HO2S, SFI | Owner-reported label text. No independent source checked. A search of EPA/CARB for the exact strings found nothing. The label is the evidence | OWNER-REPORTED |

## 2. 3.0L Vulcan V6 engine facts

| Item | Value | Class | Source / note |
|---|---|---|---|
| Layout | 60 degree V6, OHV pushrod, cam in block, 2 valves per cylinder, cast iron block | AUTHORITATIVE-RESEARCH | [Wikipedia Ford Vulcan engine](https://en.wikipedia.org/wiki/Ford_Vulcan_engine), TRS |
| Displacement | 182 cu in (3.0 L; 2,986 cc nominal) | MANUFACTURER-CONFIRMED | OG engine data table; Wikipedia |
| Bore x stroke | 89 x 80 mm (3.504 x 3.150 in) | COMMUNITY-REPORTED | Wikipedia, TRS. Not in OG |
| Compression ratio | **Unresolved**: OG prints 9.7:1 in the 3.0L column (and in the other two engine columns, which looks like a template error). TRS says 9.3:1. Wikipedia says 9.3:1 to 2003 and 9.5:1 for 2004-2007 | conflict | Do not hard-code any value |
| Power / torque | 148 hp at 5,000 rpm and 185 lb-ft at 3,750 rpm | AUTHORITATIVE-RESEARCH | [Edmunds 2004 Ranger Edge](https://www.edmunds.com/ford/ranger/2004/st-100302985/features-specs), [Cars.com 2004 Ranger specs](https://www.cars.com/research/ford-ranger-2004/specs), Autoblog. vPIC also says 148 hp. **Conflict**: TRS lists 154 hp at 5,200 and 180 lb-ft at 3,900 for 2003-2004. Ford press kit not found |
| Firing order | 1-4-2-5-3-6 | MANUFACTURER-CONFIRMED | OG engine data table |
| Cylinder numbering | #1 is the front passenger-side cylinder (cylinder 1 is "closest to the front passenger side" per a Ranger guide). Full bank layout not found | COMMUNITY-REPORTED | [TRS CMP page](https://www.therangerstation.com/tech/camshaft-position-sensor-cmp-3-0l-4-0l-5-0l-engines). Treat as UNVERIFIED until the truck is checked |
| Ignition | EDIS, distributorless waste-spark, 3-coil pack, plugs fired in pairs | MANUFACTURER-CONFIRMED (EDIS), COMMUNITY-REPORTED (coil pairs [3 4] [2 6] [1 5]) | OG; TRS |
| Cam synchronizer | Camshaft position sensor mounted in a synchronizer at the rear of the block; PCM compares CKP and CMP pulses (P1336 on mismatch) | COMMUNITY-REPORTED | TRS and parts pages; the Ranger-specific details were not in OG |
| Base timing | 10 degrees BTDC, not adjustable | AUTHORITATIVE-RESEARCH | FSM mirror, ignition timing specification |
| Timing drive | The FSM mirror index lists a "Timing Chain" page under the 3.0L; page not read | UNVERIFIED | |
| Fuel | Regular unleaded, 87 octane (R+M)/2. No methanol. OG has no E85 text | MANUFACTURER-CONFIRMED | OG "Choosing the right fuel" |
| Fuel system | SFI per the owner's label | OWNER-REPORTED | |
| Hot idle (typical, automatic) | 880-920 rpm; Ford says values may vary +/-20% | AUTHORITATIVE-RESEARCH | Already in repo (S8). Not re-read |
| Fuel pressure | 414-448 kPa (60-65 psi) with key on engine off, and the same with the engine running. The page does not say whether the regulator vacuum hose is connected | AUTHORITATIVE-RESEARCH | FSM mirror, fuel pressure specifications. Re-fetched and confirmed in the raw page. **Conflict**: TRS gives 30-40 psi for the engine in general (older trucks); the FSM page is for 2004 |
| Spark plug type | Original: AWSF32PG or AWSF32P; replacement: AWSF32PP (TRS: Motorcraft SP432) | AUTHORITATIVE-RESEARCH | FSM mirror. OG says use Motorcraft or equal and read the VECI label for the gap |
| Spark plug gap | **Three values**: label (owner-reported) 1.29-1.45 mm; FSM mirror 1.07-1.17 mm (0.042-0.046 in); TRS 0.044 in | conflict | OG says the VECI decal governs. The label governs for this truck. Ask the owner to photograph it before the app shows any gap |
| Oil capacity | 4.3 L (4.5 qt) with filter | MANUFACTURER-CONFIRMED | OG refill capacities; FSM mirror agrees |
| Oil grade | SAE 5W-20 (Motorcraft XO-5W20-QSP in the US), Ford spec WSS-M2C153-H and the API mark. OG says synthetic is optional. The 4.0L uses 5W-30 | MANUFACTURER-CONFIRMED | OG lubricant specs |
| Filters | Oil FL-400S (4.0L is FL-820S), air FA-1658, fuel FG-1080, battery BXT-59 | MANUFACTURER-CONFIRMED | OG Motorcraft part numbers |
| Coolant type | Motorcraft Premium Gold (yellow), VC-7-A (VC-7-B in CA and OR), Ford spec WSS-M97B51-A1, mix 50/50 (-34 F / -36 C protection) | MANUFACTURER-CONFIRMED | OG; FSM mirror agrees |
| Coolant capacity | 3.0L automatic 14.0 L (14.8 qt); 3.0L manual 14.3 L (15.1 qt). OG calls capacities approximate dry fill | MANUFACTURER-CONFIRMED | OG (read with `-table` mode); FSM mirror agrees |
| Thermostat | Starts to open 90 C (194 F), fully open about 97-106 C (206.6-222.8 F). FSM text prints "197-106 C", a typo | AUTHORITATIVE-RESEARCH | Already in repo (S18) |
| Charging | Internal electronic regulator, not PCM-controlled. 3.0L generator: F77U-10300-BB, 38/95 A max (builds before 11/2003); **F85U-10300-AB, 70/115 A max (builds after 11/2003)**. The owner-reported March 2004 build date falls after the change. Voltage: 12.0 V base, 13.0-15.0 V no-load at 2,000 rpm | AUTHORITATIVE-RESEARCH | FSM mirror, alternator electrical specifications. New fact; the repo had only the voltage range |
| Belt routing | Not found. The FSM mirror diagram is an image | UNVERIFIED | |

### 2.7 Flex-fuel variant (VIN position 8 V versus U)

- vPIC decodes V as 3.0 L EFI-FFV with ethanol (E85) as secondary fuel, and U as gasoline only (AUTHORITATIVE-RESEARCH).
- The EPA/DOE vehicle file has **no** 2004 Ranger flex-fuel row at all (see the recalls and fuel-economy file). So "V = flex fuel, confirmed" in the existing profile rests on vPIC pattern decoding alone. **Downgrade it to conditional/medium**; a parts-catalogue listing for a "2004 Ranger XL 3.0L V6 Flex" exists ([Ford OEM parts catalogue](https://ford.oempartsonline.com/v-2004-ford-ranger--xl--3-0l-v6-flex/electrical--abs-components), COMMUNITY-REPORTED), so the variant likely existed.
- Forum posters say flex trucks differ in stainless fuel lines, higher-flow injectors, a fuel composition sensor and PCM calibration ([Ford-Trucks thread](https://www.ford-trucks.com/forums/387307-3-0-l-flex.html), COMMUNITY-REPORTED). Not verified.
- For a U truck: the owner guide forbids methanol fuel and has no E85 statement, so do not assume E85 is acceptable.
- Whether a flex-fuel regular-cab Edge 4x4 was built: UNVERIFIED.

## 3. Fluids, intervals and maintenance

### 3.1 Intervals (the Ford Scheduled Maintenance Guide itself was NOT retrieved)

The owner guide defers all intervals to the Scheduled Maintenance Guide (OG pages 193, 197, 228). The official PDF host was not reachable (404 on guessed paths; ManualOwl returned 403). The list below is the FSM mirror's service-interval pages, read through a summariser, so "if equipped" notes may have been lost. **Medium confidence at best; treat as indicative.**

| Interval (miles) | Items listed by the FSM mirror | Class |
|---|---|---|
| Normal: every 5,000 | Replace engine oil and filter; rotate tires | AUTHORITATIVE-RESEARCH, medium |
| Normal: 30,000 and 60,000 | Inspect wheel bearing, steering and suspension, exhaust, driveshaft, cooling system, brakes, ball joints. Replace oil, filter, fuel filter, air filter, cabin filter, **automatic transmission fluid** | AUTHORITATIVE-RESEARCH, low (the cabin filter and the ATF entries look odd for a Ranger; unconfirmed) |
| Normal: 100,000 | Replace spark plugs, PCV valve, coolant (yellow), oil and filter; clean fuel injectors; inspect drive belt | AUTHORITATIVE-RESEARCH, medium |
| Normal: 150,000 | Replace wheel bearing, ATF and filter, transfer case fluid, differential fluid, drive belt, coolant | AUTHORITATIVE-RESEARCH, medium |
| Severe: letters T, I, D, O (E and S not shown) | Towing, idling or short trips, dusty roads, off-road. Oil and filter at 3,000 miles or 3 months; ATF at 30,000 and transfer case at 60,000 miles under off-road use; fuel filter at 15,000 miles under idling or dusty conditions | AUTHORITATIVE-RESEARCH, medium |

OG itself says to check tire pressure every six months per the Scheduled Maintenance Guide (OG page 197 text).

### 3.2 Automatic transmission (5R44E, from code D)

| Item | Value | Class |
|---|---|---|
| Fluid | MERCON V (Motorcraft XT-5-QM). OG warns MERCON and MERCON V are not interchangeable and not to mix. Check the dipstick handle | MANUFACTURER-CONFIRMED |
| Dry-fill capacity | 4x4, 3.0L or 4.0L, automatic: 9.8 L (10.3 qt), approximate; set the level by the dipstick | MANUFACTURER-CONFIRMED |
| TSB note | A customer-satisfaction program (04B22, May 2005) concerns wrong ATF causing harsh or delayed reverse. See the recalls file | AUTHORITATIVE-RESEARCH |

### 3.3 Transfer case, axles, brakes, power steering

| Item | Value | Class |
|---|---|---|
| Transfer case | Motorcraft MERCON ATF (XT-2-QDX, MERCON), 1.2 L (1.25 qt). FSM mirror: 1.2 L (1.3 qt), fill to the filler plug edge | MANUFACTURER-CONFIRMED; FSM agrees |
| Front axle | Motorcraft SAE 80W-90 premium rear axle lubricant, Ford spec WSP-M2C197-A. OG capacity 1.7 L (3.6 pt); **FSM mirror 1.54 L (3.25 pt)**, a small conflict. Use the fill-hole level | MANUFACTURER-CONFIRMED; conflict on volume |
| Rear axle | Motorcraft SAE 80W-90, 2.4-2.5 L (5.0-5.3 pt). Traction-Lok: 2.2-2.4 L (4.75-5.0 pt) **plus** 118 mL (4 oz) friction modifier XL-3 (spec EST-M2C118-A) for a complete refill. FX4 Level II uses 75W-140 synthetic | MANUFACTURER-CONFIRMED |
| Brake and clutch fluid | Motorcraft High Performance DOT 3 (PM-1), Ford spec ESA-M6C25-A and DOT 3. FSM mirror agrees | MANUFACTURER-CONFIRMED |
| Power steering | Motorcraft MERCON ATF (XT-2-QDX); fill to the line on the reservoir | MANUFACTURER-CONFIRMED |
| Fuel tank | Regular cab short wheelbase 64.4 L (17 gal) | MANUFACTURER-CONFIRMED |

### 3.4 A/C label cross-check

| Label value (OWNER-REPORTED) | FSM mirror | Verdict |
|---|---|---|
| R-134a | R-134a, Ford P/N YN-19, spec WSH-M17B19-A | Consistent |
| PAG oil 266 cc (9 fl oz), WSH-M1C231-B | 266 mL (9 oz), PAG compressor oil F7AZ-19589-DA (Motorcraft YN-12-C), WSH-M1C231-B | Consistent, including the Ford spec number |
| Charge 850 g (1 lb 14 oz) | 33 oz (0.94 kg) | **Does not match.** The FSM value is about 10% higher. Possible causes: a different configuration (for example rear heat or SuperCab), a revision, or a typo. The label governs. Ask for a photo |
| SAE J639 | SAE J639 is the SAE standard for safety and design of motor vehicle refrigerant vapor compression systems (R-134a service fittings and system safety). Public abstract only; the standard text is paywalled and was not read. The 2005 and 2011 editions are listed at [SAE Mobilus](https://saemobilus.sae.org/content/j639_200506) | AUTHORITATIVE-RESEARCH |

### 3.5 Battery group size cross-check

- OG lists the Motorcraft battery as BXT-59 for all three engines (MANUFACTURER-CONFIRMED).
- BCI group **59** is a real designation: maximum 255 x 193 x 196 mm (10 1/16 x 7 11/16 x 7 3/4 in), SAE top post (terminal type A), assembly figure 21, original-equipment cold-cranking range listed as 540 A (AUTHORITATIVE-RESEARCH, BCI PDF page 16).
- **"59-C" was not found.** The BCI table has no "C" suffix for 59. It is probably a retailer or brand suffix, so what it means (for example a terminal or case variant) is UNVERIFIED. The owner's 590 CCA is above BCI's 540 A reference, which is normal for an aftermarket battery.
- Check by measuring the case and the terminal layout, or reading the battery label.

### 3.6 Tires

OG tells owners to use the pressures on the certification and tire labels and does not print a fixed pressure. The owner-reported 30 psi cold (205 kPa) for P245/75R16 is therefore the number to use (OWNER-REPORTED). A Ford TSB, 17490 (Jan 2004), covers early front-tire heel and toe wear on the Goodyear P245/75R16 tire; see the recalls file.

## 4. Network topology (ABS, 4WD, cluster)

| Question | Finding | Class |
|---|---|---|
| Networks | Three. The PCM is the only module on SCP (J1850 PWM). The instrument cluster is the only module on CAN. The smart junction box, the restraints control module, the ABS module and the 4WD control module (if fitted) are on a single-wire ISO 9141 network that only answers a scan tool | AUTHORITATIVE-RESEARCH (FSM mirror text). The 3.0L VIN U page repeats the 4.0L page (the repo's S4), so this is now two pages from the same mirror, not independent evidence |
| Existing profile claim "Instrument cluster, network: CAN" | **Kept, not upgraded.** It matches the FSM mirror on both engine pages. Label it "FSM mirror, untested". A forum snippet (already in the repo's conflicts table) puts the cluster on SCP, and a 2004 Focus manual puts its cluster on CAN or SCP depending on engine, so cluster wiring varies by Ford model. I found no Ranger source that contradicts the mirror | AUTHORITATIVE-RESEARCH, single source family |
| ABS | OG heading is "Four-wheel anti-lock brake system (ABS)", text says "Anti-lock Braking System" | MANUFACTURER-CONFIRMED (heading) |
| 4WD | OG describes an Electronic Shift 4WD system "if equipped" with 4WD Low indicator, and a transfer case that allows selecting 4WD. Whether this Edge has the push-button electronic shift or a floor lever is not decided here | MANUFACTURER-CONFIRMED (both exist) |
| Application | Only the PCM answers generic OBD-II. Do not send anything to pin 7 or CAN pins from this app (see CLAUDE.md invariant 2) | |

## 5. Corrections and conflicts affecting the repo

1. **VIN V flex fuel:** profile says "confirmed" on a vPIC pattern alone and the EPA 2004 file has no flex row. Downgrade to conditional (section 2.7).
2. **Transmission code D:** upgrade from "conditional, medium" to confirmed 5R44E on the strength of OG page 239.
3. **Generator rating:** add the 70/115 A part for builds after 11/2003.
4. **Spark plug gap and A/C charge:** FSM mirror and owner label disagree; the label governs. Do not show either number as a limit until a photo of the label is seen.
5. **Compression ratio, horsepower and front-axle capacity:** unresolved conflicts, listed above.
6. **Fuel pressure:** the existing text does not give one; the 2004 value is 60-65 psi per the FSM mirror, not the 30-40 psi that older community pages quote.

## Open questions that need the physical truck or the owner

1. Photograph of the VECI under-hood label: confirm the spark plug gap, A/C charge and that the engine family reads as the owner typed it.
2. Transmission identification tag on the case: confirm 5R44E.
3. Rear axle tag under a differential cover bolt: confirm R7 (8.8 inch, limited slip, 4.10) and Traction-Lok.
4. Is the 4x4 shifter a dash push-button (electronic shift) or a floor lever? Does the 4WD control module respond?
5. Has the ATF in the transmission ever been changed, and with which fluid (MERCON V on the dipstick handle)?
6. Does the truck have a rear ABS-only or a four-wheel ABS setup (sensors on all four wheels)?
7. Battery: read the full model number on the label (what "59-C" stands for) and measure the case.
8. VIN position 8: confirm U (not V) and whether there is an E85 or flex-fuel fuel-door label. Do this on the truck, not in the app.
9. Ford Scheduled Maintenance Guide for the 2004 Ranger (5th printing): the owner should supply the booklet or a clear copy to settle intervals.
10. Build plant and exact date (door label) to confirm the generator change date and which TSBs apply.
