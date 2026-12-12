# Protocol analysis: SAE J1850 PWM on the 2004 Ranger

All sources accessed 2026-12-11. Source IDs resolve to URLs in [agents/01-vehicle.md](agents/01-vehicle.md). **calc** = our arithmetic; **inference** = our reasoning. SAE J1850, J1979, and J2178 are paywalled and were not read.

## 1. Physical layer

| Property | Value | Conf. | Source |
|---|---|---|---|
| Ford name | SCP (Standard Corporate Protocol) | high | S4 |
| Bit rate | 41.6 kbps | high | S30, S31 |
| Wiring | Two-wire differential, DLC pin 2 (+) and pin 10 (-) | high | S5, S6 |
| Levels | High 3.80-5.25 V, low 0.00-1.20 V | medium | S31 |
| Bit time | 24 us; active 8 us for "1", 16 us for "0" | medium | S31 |
| Start of frame | Active 48 us | medium | S31 |
| Maximum length | 12 bytes | medium | S31 (S32 says 1-11 bytes) |
| Responder on this truck | PCM only | high | S4 |

**Polarity conflict:** the service text (S4) calls circuit 915 "plus" and 914 "minus". The connector view and wiring diagram (S5, S6) show 914 = SCP+ on pin 2 and 915 = SCP- on pin 10. Two drawings agree with the standard pinout, so use pin 2 = plus.

## 2. Frame format

```
request :  61 6A F1 | 01 0C       | CRC  [IFR]
response:  41 6B 10 | 41 0C A B   | CRC  [IFR]
           type target source
```

| Field | Request | Response | Conf. | Source |
|---|---|---|---|---|
| Priority / type | `61` | `41` | high / medium | S16, S33; the response byte was seen only in a search summary |
| Target (functional) | `6A` | `6B` | high | S33 |
| Source | `F1` (tool) | `10` (PCM, "almost always" on Ford) | medium | S16, S33 |

- S33 uses `F0` as its tool address. `F1` is the ELM327 convention and what S16 reports on a Ford.
- VPW uses `68 6A F1` (S34). Do not reuse it for this truck.
- PWM requires an acknowledgement (in-frame response) for every message. The ELM327 sends it automatically (S30).
- VIN and other long replies arrive as numbered frames, not ISO-TP (S34).
- Physical addressing for Mode `$22` is **unverified here**: S16 used `C4 10 F1` on a 1995 Mustang; S33 gives `64 10 F0`.

**Parser rules (inference):** accept a reply only if the target is `6B`, the mode is request + `$40`, and the PID echoes. Expect one responder. Log a second responder as unexpected.

## 3. ELM327 setup

| Step | Command | Why |
|---|---|---|
| Reset | `ATZ` | |
| Echo off | `ATE0` | |
| Headers on | `ATH1` | Verify the source address |
| Protocol | `ATSP1` | 1 = SAE J1850 PWM, 41.6 kbaud (S30) |
| First request | `0100` | Support bitmap |
| Adaptive timing | Leave at default | Elm recommends this for 99% of vehicles (S30) |
| Voltage | `ATRV` | Adapter measurement, rounded to 0.1 V (S30) |

- If `ATSP1` + `0100` fails with the key ON, report it. Do not silently search other protocols.
- **Adapter check:** PWM uses its own transceiver circuit (pins 2 and 10). An adapter that works on a CAN vehicle may still not support PWM; S34 says the OBDLink EX lacks it.
- **Never emit:** Mode `$04`, Mode `$08`, on-demand self-tests, output tests, or any write or programming service. Never drive pin 13.

## 4. Timing and throughput

| Item | Value | Basis |
|---|---|---|
| Request on the wire (6 bytes) | 1.2 ms | calc: 48 us + 48 x 24 us, excluding IFR and gaps |
| RPM reply on the wire (8 bytes) | 1.6 ms | calc: 48 us + 64 x 24 us, excluding IFR and gaps |
| ELM327 default wait for further replies | 200 ms | S30 |
| Rate, 50 ms replies and 200 ms timeout | About 4 queries/s | S30 |
| Rate, timeout cut to 100 ms | About 7 queries/s | S30 |
| Rate with expected-reply digit (`010C1`) | 10-12 replies/s | S30, for a two-module VPW vehicle |
| Actual rate on this truck | **unknown** | Measure and report it |

The wire is not the bottleneck. Reply latency and timeout waits are.

- Rates are **shared across all PIDs**: 10 replies/s over 10 PIDs is 1 Hz each.
- Elm warns that before the April 2002 J1979 revision, J1850 requests faster than one per 100 ms were not allowed, and older vehicles may not tolerate more (S30). California's MY2004+ rule says J1850 vehicles may not require that delay (S12). Which rule this PCM was certified under is unknown.
- **Recommended default (inference):** one request in flight, at least 100 ms between requests. Offer faster polling as opt-in with back-off.
- The reply digit must not be too low, or acknowledgements are missed and the bus gets retries (S30). One PCM makes `1` reasonable for single-frame PIDs. Do not use it for Modes `$03`, `$06`, `$07`, or `$09`.

Suggested tiers at about 8 queries/s (**inference**): RPM every other slot (about 4 Hz); speed, MAF, throttle, and trims about 0.5 Hz; temperatures, readiness, and `ATRV` every 5-10 s.

Timestamp each sample on arrival. PIDs in one sweep are **not simultaneous**; do not compute cross-signal features as if they were.

## 5. Why OBD polling cannot capture cranking voltage

| Obstacle | Detail | Basis |
|---|---|---|
| No voltage PID | `$42` is not expected on this truck | S9, S12 |
| Event is too fast | One published scope capture shows about 8.0 V at 100 ms, recovering to about 10 V by 200 ms | S35, snippet only, not a Ranger |
| Polling is too slow | 4-12 samples/s = one per 80-250 ms, so the dip can fall between samples | calc |
| Ripple is aliased | A six-cylinder engine cranking at an assumed 200 rpm has 3 compressions per rev = 10 Hz. Needs well over 20 samples/s | calc |
| Source may drop out | PCM and adapter behaviour during cranking is undocumented. Ford suspends OBD monitors below 11.0 V | S11; drop-out unknown |
| Wrong location | Pin 16 is fed through a 20 A fuse and harness, not the battery post | S6 |

`ATRV` is better but still not enough. It reads the adapter's own input rather than asking the PCM, and the reply begins about 9 ms after the command (S30). Serial or Bluetooth latency, no hardware trigger, and 0.1 V rounding remain. A series of `ATRV` reads during cranking can show that voltage **went at least this low**. It cannot give the true minimum or show that cranking was healthy.

**UI rule:** label it "lowest sampled voltage (may miss the true minimum)" with the achieved sample rate. Never turn a missed dip into a pass.

### What can capture it

| Method | Suitable for |
|---|---|
| Oscilloscope or logger on the battery posts | True minimum, dip shape, ripple. 1 kS/s or more is our recommendation (inference) |
| Two channels: battery **post** and cable **clamp** | Shows terminal corrosion directly: the difference under load is the connection's voltage drop |
| Multimeter with min/max capture | Cheap screening. Check its capture time |
| Voltage-drop test while cranking | Finds the bad cable or joint without a logger |

A single voltage reading cannot separate a weak battery from a corroded terminal. The post-to-clamp comparison can.

### What OBD is still good for

- Resting and running voltage trend through `ATRV`, against Ford's 13-15 V running range (S21).
- A readiness reset, suggesting the PCM lost battery power or codes were cleared (S11).
- Whether the PCM answers at key ON when the truck will not crank.
- RPM at zero versus above zero during an attempt, if the PCM keeps answering (unknown).

## 6. Other networks on the same connector

| Network | Pins | Modules | v1 scope |
|---|---|---|---|
| ISO 9141 | 7 | SJB, RCM, ABS, 4WD | Out. Modules cannot start communication; the tool must request everything (S4). No public message set found |
| CAN | 6, 14 | Instrument cluster only | Out. 500 kbps is reported by one owner (S14) |

Recommendation: keep airbag (RCM) traffic out of scope permanently. It is a safety system, and no generic read-only definition was found.
