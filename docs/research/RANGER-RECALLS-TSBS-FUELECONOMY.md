# 2004 Ford Ranger: recalls, TSBs, complaints and EPA fuel economy

Access date for every source: 2026-12-14. Companion: [RANGER-3.0-VULCAN-SPECS.md](RANGER-3.0-VULCAN-SPECS.md).

**Evidence-quality summary.** Recall records come straight from NHTSA's recall API (`https://api.nhtsa.gov/recalls/recallsByVehicle?make=ford&model=ranger&modelYear=2004`, 12 records) and are AUTHORITATIVE-RESEARCH; Ford campaign numbers were read from each record's own remedy text. **Whether any recall applies to a given truck can only be checked by VIN on Ford's or NHTSA's recall-lookup pages. The owner must do that locally; this project never stores or sends a VIN.** NHTSA's bulletin endpoint was not reachable (403), so the TSB list is a third-party summary of NHTSA's database from carcomplaints.com (55 distinct bulletins shown against a claimed 73), COMMUNITY-REPORTED and incomplete; bulletin text was not read, and the build-date cut-offs it quotes are notes, not applicability tests. Complaint counts come from NHTSA's complaint API (405 records for model year 2004, all engines); complaints are not diagnoses. Fuel economy comes from the EPA/DOE fueleconomy.gov vehicle file. The live site refused connections from this network, so the file was read from the Internet Archive copy taken on 2026-11-29; the two relevant rows were cross-checked against a California Air Resources Board mirror (driveclean.ca.gov). Nothing here has been tested on a real truck.

## 1. NHTSA recalls (model year 2004 Ranger, all engines)

Dates are the NHTSA "report received" date. "Park it" is NHTSA's do-not-drive flag.

| NHTSA ID | Ford ID | Component | Report date | Summary | Park it | Notes |
|---|---|---|---|---|---|---|
| 04V331 | 04S19 | Frame, underbody shields | 2004-07-14 | Some pickups may have an improperly formed centre frame-rail flange; in a side impact it could puncture the fuel tank (fuel leak, fire). Remedy: dealer inspects the frame; if defective Ford replaces the vehicle. Recall began 2004-07-19 | No | The record says "certain pickup trucks"; which VINs is VIN-only. Truck build date (March 2004) is before the recall start |
| 11V352 | 11C18 | Exterior lighting, tail lamps | 2011-07-13 | Multifunction switch slider may deform and stop turn signals, tail, hazard or brake lights. Covers service parts for 2004-2011 Rangers and other models. Remedy: replace switch | No | Applies only where the affected switch was fitted as a service part (VIN check) |
| 14V343 / 14V787 | n/a | Air bags | 2014 | Predecessor campaigns, now superseded; named inside the later records | n/a | Not returned as separate 2004 records by the API |
| 15V322 | 15S22 | Passenger frontal air bag inflator | 2015-05-28 | Moisture intrusion may make the inflator rupture. Covers 2004-2006 Rangers built 2003-03-24 to 2006-05-04. Partially supersedes 14V787. Recall began 2015-12-04 | No | Superseded by 17V788 |
| 16V036 | 16S03 | Driver frontal air bag inflator | 2016-01-25 | Excessive internal pressure may rupture the inflator. Same build range. Supersedes 14V343. Recall began 2016-02-26 | No | Superseded by 17V787 |
| **17V787** | 17S42 | Driver frontal air bag inflator | 2017-12-11 | Final repair; replace with an alternate inflator. Recall began 2018-01-16 | **Yes: owners are advised not to drive until repaired** | Supersedes 16V036 |
| **17V788** | 17S42 | Passenger frontal air bag inflator | 2017-12-11 | Final repair; replace with an alternate inflator. Supersedes 15V322 | **Yes: owners are advised not to drive until repaired** | |
| 21V076 | 21S05 | Frontal air bags | 2021-02-17 | A driver or passenger inflator fitted as a replacement part may explode from propellant degradation in high humidity and heat. 2004-2006 Rangers. Dealer inspects and replaces module or inflator if needed. Began 2021-03-17 | No | Applies only if a replacement inflator was fitted |
| 21V081 | 21S05 | Frontal air bags | 2021-02-16 | Same defect, across 2004-2011 Ranger and other Ford models | No | Same condition |
| 23V125 | 23S08 | Passenger inflator | 2023-02-24 | Replacement passenger inflators from an earlier recall may have been installed wrongly. Fully superseded by 23V306 | No | |
| 23V306 | 23S08 | Passenger inflator | 2023-04-28 | Expands and replaces 23V125; dealer inspects and reinstalls the inflator as needed | No | Applies only if the passenger inflator was replaced under an earlier recall |
| 06E065, 09E025 | n/a | Aftermarket combination lamps (AJ Motorsport; DOPE, Inc.) | 2006, 2009 | Equipment recalls for aftermarket lamps lacking amber side reflectors | n/a | Not Ford vehicle recalls; relevant only if those lamps were fitted |

Reading note: the inflator recalls cover Rangers built 2003-03-24 through 2006-05-04. A 2004 Ranger built in March 2004 would sit inside that window; the owner's actual build month is kept in the local overlay file, not here. Being in the build range does not prove a truck was included. Lookup by VIN is required. Two of these records carry the do-not-drive flag, which makes the lookup a safety priority.

How to check without leaving a record here: use Ford's owner recall page and NHTSA's VIN lookup (`nhtsa.gov/recalls`) in a browser, then record only "checked, date, result" in the repo's notes, never the VIN (CLAUDE.md invariant 8).

## 2. Technical service bulletins (third-party summary, incomplete)

Source: [carcomplaints.com 2004 Ranger TSB list](https://www.carcomplaints.com/Ford/Ranger/2004/tsbs/) (COMMUNITY-REPORTED, a re-presentation of NHTSA's TSB records). Descriptions are paraphrased. A bulletin's existence does not mean a given truck needs it.

| Bulletin | Date | Topic | Relevance |
|---|---|---|---|
| 05263 | 2005-01 | MIL with misfire codes P0300-P0306, P0316, 3.0L 2-valve Vulcan | 3.0L |
| 0415 | 2004-01-26 | Lower-engine oil leaks, 3.0L 2-valve Vulcan | 3.0L |
| 17234 | 2003-09 | Oil leaks from the filter area, 3.0L 2-valve | 3.0L |
| 17227 | 2003-09 | Accessory drive belt noise, 3.0L built before 2003-09-18 | 3.0L |
| 17771 | 2004-05 | Surge at steady throttle in first five minutes after a cold start | Engine, all |
| 18346, 18364 | 2004-12, 2005-01 | Hard start or flooding when cold | Engine, all |
| 18375, 17484 | 2004-2005 | High idle on cold start | Engine, all |
| 04174 | 2004-09-06 | MIL on with lean codes: diagnostic tips | Engine, all |
| 17265 | 2003-10 | Various PCM or instrument-cluster concerns | Cluster, PCM |
| 042107, 04217 | 2004-11 and 12 | General PCM programming procedures | PCM, transmission |
| 05611 | 2005-04 | No 3rd gear, DTC P0733, flashing TCIL, built before 2004-09-23 | Automatic transmission |
| 04B22 | 2005-05-27 | Wrong ATF causes delayed or harsh reverse (customer satisfaction program) | Automatic transmission |
| 0645, 05252 | 2006 | Neutral-tow capability service kit | Transfer case, power train |
| 04237 | 2004-11-29 | Driveshaft thump or clunk on light acceleration or stopping | Driveline |
| 03048 | 2003-01 | Driveshaft clunk, 4x4 SuperCab with automatic and steel driveshaft | 4x4 (SuperCab only) |
| 030508 | 2005-04 | Front axle vent tube fluid leak, 4x4 | 4x4 |
| 05101 | 2005-06 | Limited-slip axle chatter or shudder in low-speed turns, built before 2005-04-01 | Rear axle (limited slip) |
| 17132, 18347 | 2003-09, 2004-12 | ABS DTC C1233 and C1234 reversed in the module | ABS |
| 17429 | 2003-12 | Uneven tire wear on 4x4s with Goodyear P245/75R15 | 4x4 tires |
| 17490 | 2004-01 | Excessive front heel and toe wear at low mileage, Goodyear P245/75R16 | Factory tire size |
| 03L14 | 2003-10 | VECI label replacement with an incorrect vacuum schematic | 2.3L only |

Other bulletins on the list cover steering noise, rear brake grabbing, starter noise, seat belts, air bag squeak, wipers, and body items; not repeated. **No bulletin about a no-start or no-crank condition was listed**, which does not rule one out. A bulletin for a 2003 Ranger (16610) quoted in the repo covers loss of PCM communication; its 2004 applicability remains unknown.

## 3. NHTSA complaints (counts only; complaints are not diagnoses)

405 complaints are filed under model year 2004 Ranger, across all engines and drivetrains, filed between 2003 and 2026. They are consumer submissions, not verified failures. A complaint can list more than one component.

| Component group (all 2004 Ranger complaints) | Complaints mentioning it |
|---|---|
| Air bags | 189 |
| Structure | 46 |
| Suspension | 29 |
| Power train | 27 |
| Service brakes | 23 |
| Vehicle speed control | 19 |
| Hydraulic (brakes) | 19 |
| Electrical system | 17 |
| Tires | 17 |
| Engine and engine cooling | 17 |
| Fuel system | 16 |

Among the 136 complaints whose partial VIN carries U in position 8 (the 3.0L gasoline pattern), 79 mention air bags and 16 mention a crash, with fewer than 8 each for power train, engine, speed control, electrical, structure and suspension. Position 8 on a complaint is the filer's partial entry and may be wrong or missing for 48 records, so treat this as a rough split only. The air bag peak reflects the inflator recalls above, not an engine fault. No complaint category here supports a conclusion about the owner's truck.

## 4. EPA/DOE fuel economy (2004 Ranger, 4WD, 3.0L)

Source: fueleconomy.gov `vehicles.csv`, Internet Archive snapshot of 2026-11-29 (`http://web.archive.org/web/20261129155802/https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip`). AUTHORITATIVE-RESEARCH. Ratings are the old-method EPA numbers for the model year. Fuel type for all rows: regular gasoline.

| fueleconomy.gov ID | Engine | Transmission | Drive | City | Highway | Combined | Annual fuel cost (EPA est.) | EPA test data flag |
|---|---|---|---|---|---|---|---|---|
| **20054** | 3.0 L, 6 cyl | Automatic 5-speed (lock-up) | 4WD | 15 | 18 | 16 | $3,550 | N |
| **20055** | 3.0 L, 6 cyl | Manual 5-speed | 4WD | 15 | 19 | 17 | $3,350 | Y |

- **Match for this truck:** transmission code D = automatic 5R44E, so **ID 20054 (15 / 18 / 16 mpg)** is the matching row. ID 20055 is only for a 5-speed manual.
- For reference (not this truck): 4.0L 4WD automatic ID 20056 is 14 / 18 / 15; 4.0L 4WD manual ID 20057 is 14 / 17 / 15. 3.0L 2WD automatic ID 19987 and manual ID 19988 are 16 / 21 / 18.
- **Flex-fuel:** the EPA file has **no 2004 Ranger flex-fuel row** under the same model name. The existing profile says VIN position 8 V = flex fuel "confirmed"; that rests only on NHTSA vPIC pattern decoding. EPA's silence does not prove no FFV was built, but it is a reason to downgrade the claim.
- California smog rating for ID 20054 is 1 on the California Air Resources Board site (a rating, not a bin). The owner's Tier 2 Bin 9 and ULEV statement was not independently checked; the label is the evidence.

## 5. What this does not tell us

- Whether any recall is open on this truck: VIN lookup only.
- Whether the truck received a replacement inflator (affects 21V076, 21V081, 23V125, 23V306): ask the owner for repair paperwork.
- TSB text: only titles were read; no bulletin applicability was assessed.
- Real-world fuel economy: EPA ratings are lab-based. The app should not alert on them.

## Open questions that need the physical truck or the owner

1. Run the VIN on Ford's recall page and NHTSA's lookup, locally, and record only the date and result. Specifically look for 17S42 (do-not-drive) and 21S05.
2. Has the truck ever had its air bag inflators replaced? Any dealer paperwork?
3. Was the frame recall inspection (04S19) done, if it applies to this VIN?
4. Which rows of the TSB list were done at a dealer? Service records for ATF changes (04B22) and tire wear (17490) would help.
5. Does the door label show a build month and plant that fall in the inflator recall range (2003-03-24 to 2006-05-04)? Read it from the label, do not type the VIN into this repo.
6. Does the truck show a flex-fuel label near the fuel door? Confirms whether the V variant even needs discussion.
7. Obtain the Ford NHTSA bulletin texts for 05263, 0415, 17227, 17234, 17771, 18346, 18364 if any symptoms match.
