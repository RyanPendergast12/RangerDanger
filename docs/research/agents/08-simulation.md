# 08 - ELM327/STN protocol facts for the transport and simulator

Accessed: 2026-12-11. No vehicle or adapter was contacted; nothing here was confirmed on the 2004 Ranger.

Confidence: **H** = stated in a primary datasheet/manual. **M** = secondary source, or a direct inference from a primary one. **L** = general practice, unsourced.

## Sources

| Id | Source | Use |
|---|---|---|
| ELM | ELM327 datasheet rev DSK (v2.2, 95 pp): https://www.elmelectronics.com/wp-content/uploads/2017/01/ELM327DS.pdf | commands, errors, examples |
| STN | OBDLink FRPM rev F: https://www.scantool.net/scantool/downloads/682/obdlink_frpm_f.pdf | ST commands, STN errors |
| FD | freediag source: https://github.com/fenugrec/freediag (`scantool/scantool.c`, `diag_l2_saej1850.c`, `diag_l3_saej1979.c`) | PWM header, message lengths, mode 06 limit bit |
| POBD | python-OBD `protocol_legacy.py` (GPL-2.0): https://github.com/brendan-w/python-OBD | legacy reassembly |
| WIKI | https://en.wikipedia.org/wiki/OBD-II_PIDs | readiness bits, mode 09 notes |

SAE J1979 and J1850 are paywalled and were **not** read. Statements about them come through the sources above. freediag and python-OBD were read for facts only; do not copy their code into this Apache-2.0 repo.

## Line protocol

- 8N1. ELM default 9600 or 38400 baud (pin 6 / PP 0C). STN: ICs 9600, USB OBDLink 115200, Bluetooth varies. **H**
- Commands end with CR (0x0D). Case, spaces and control characters in input are ignored. **H**
- Reply lines end with CR, or CR LF when linefeeds are on (`ATL1`). Prompt is `>` (0x3E); always wait for it before sending again. **H**
- A bare CR **repeats the last command**. Never use it as a wake-up or sync byte. **H**
- Any character received during an OBD operation aborts it and prints `STOPPED`. **H** (STN ignores LF for this.)
- NUL (0x00) bytes may be inserted in output; drop them. **H**
- An incomplete command with no CR is dropped after about 20 s with `?`. **H**
- Defaults after reset: echo on, spaces on, headers off, adaptive timing 1, `ATST 32`. Linefeed default follows a pin. **H**
- Exact blank-line layout (`reply\r\r>`, and leading CRs after `ATZ`) is common behaviour, not specified. **L** Split on CR/LF and discard empty lines.

## Commands

| Command | Reply | Conf. |
|---|---|---|
| `ATZ` | `ELM327 v2.2` (genuine). STN prints `ELM327 v1.4b`. Reset takes about 800 ms | H |
| `ATWS` | same ID string, no LED test, about 2 ms | H |
| `ATI` | same ID string, no reset | H |
| `AT@1` | `OBDII to RS232 Interpreter` | H |
| `ATE0` `ATL0` `ATS0` `ATS1` `ATH1` `ATAT1` `ATST hh` `ATSP1` `ATSP0` `ATTP1` | `OK` (`ATE0` itself is still echoed) | H |
| `ATDP` | `SAE J1850 PWM`, or `AUTO, SAE J1850 PWM` | H (VPW example in ELM, PWM by substitution) |
| `ATDPN` | `1`, or `A1` when auto search is enabled | H |
| `ATRV` | `12.6V` | H |
| `STI` | `STN2232 v5.10.3` (format `STN<id> vX.Y.Z`) | H |
| `STDI` | `OBDLink MX+ r3.2.1` (format `<name> rX.Y.Z`; `rX.Y` before fw 5.6.19) | H |
| `STI`/`STDI` on a plain ELM327 | `?` | M |
| `STVR` | `12.34` (no `V`) | H |
| unknown command | `?` | H |

Notes:

- "ELM327 v1.5" is **not** a genuine version ("Elm Electronics never made a v1.5"); it indicates a clone. `v1.4a` is also never-made. **H**
- `ATSP h` writes the adapter EEPROM; `ATTP h` does not write until a protocol is found valid (and memory is on). `ATSP0` also skips the write. `ATTP1` is the gentler choice. **H**
- `ATST hh`: hh x 4 ms; default 0x32 = 200 ms; `00` restores the default. With adaptive timing it is the maximum. **H**
- `ATAT0/1/2`: off / auto (default) / aggressive. **H**
- A trailing single hex digit (`01051`) limits the number of replies. On J1850 PWM a too-small number leaves ECU frames unacknowledged and causes retries, so do not use it. **H**
- Vehicles older than the APR2002 J1979 edition may not tolerate requests closer than 100 ms apart. A conservative minimum gap is sensible. **H** for the statement, **M** for applying it to this truck.

## Error and status strings

| String | Meaning | In |
|---|---|---|
| `?` | not understood | ELM, STN |
| `NO DATA` | no reply before timeout | ELM, STN |
| `UNABLE TO CONNECT` | all protocols tried, none found | ELM, STN |
| `SEARCHING...` | auto search running; informational, precedes the data | ELM |
| `BUS INIT: ...OK` / `BUS INIT: ...ERROR` | ISO/KWP only (protocols 3-5); the dots appear only for slow init. Not expected on PWM | ELM, STN |
| `BUS BUSY` | no idle gap to send in | ELM, STN |
| `BUS ERROR` | invalid signal / wiring | ELM, STN |
| `FB ERROR` | transmitted level not seen at receiver | ELM, STN |
| `CAN ERROR` | CAN init/send/receive problem | ELM, STN |
| `DATA ERROR` | reply format wrong | ELM, STN |
| `<DATA ERROR` | **suffix** on a data line: bad checksum/format | ELM, STN |
| `<RX ERROR` | **suffix** on a data line: CAN receive error | ELM, STN |
| `BUFFER FULL` | adapter buffer overflow, data lost | ELM, STN |
| `STOPPED` | interrupted by a received character | ELM, STN |
| `LV RESET` | brown-out; full reset, **all settings lost** (echo/headers return to default) | ELM, STN |
| `LP ALERT` / `!LP ALERT` | low power in 2 s | ELM, STN |
| `ACT ALERT` / `!ACT ALERT` | inactivity warning | ELM, STN |
| `ERRxx` (e.g. `ERR94`) | internal error; ERR94 also resets settings | ELM |
| `OUT OF MEMORY`, `UART RX OVERFLOW`, `FC RX TIMEOUT` | STN-specific | STN |

Match the suffix forms before the bare forms. After `LV RESET`, an unexpected `ELM327 v...` line, or `ERR94`, rerun initialisation.

## J1850 PWM framing

With `ATH1` a line is: 3 header bytes, up to 7 data bytes, 1 checksum (max 11 bytes). IFR bytes are not shown. **H**

- Request header (PWM): `61 6A F1` (priority, functional target, tester). FD, plus several independent open-source projects. **M**
- Response header (PWM): `41 6B 10`. `6B` = functional response target, `10` = engine controller. ELM prints the VPW equivalent `48 6B 10` (and `48 6B 18` for the transmission). The PWM first byte `41` was **not** found in a captured log. **M** Do not hard-code it: use byte 3 as the ECU address and validate by checksum and SID.
- Checksum: CRC-8/SAE-J1850, poly 0x1D, init 0xFF, xorout 0xFF, over header + data. Reproduced here on both ELM sample lines (`...11 FA`, `...00 C0`) and the standard check value 0x4B. **H**
- With `ATH0` the header and checksum are removed; multiple ECUs cannot be told apart.
- With `ATS0` the spaces go: `416B104100BE1FB81032`.

## Service formats on J1850 (differ from CAN)

| Service | Request | Response data | Source / conf. |
|---|---|---|---|
| 01 | `01 PID` | `41 PID data` | ELM H |
| 02 | `02 PID FF` (FF = frame number, normally 00) | `42 PID FF data`, one byte longer than mode 01 | FD M |
| 02 PID 02 | `02 02 00` | `42 02 00 DTChi DTClo`; `00 00` = no freeze frame stored | FD, WIKI M |
| 03 | `03` | `43` + exactly 3 DTCs (6 bytes) padded with `00`. **No count byte.** More than 3 DTCs = more `43` lines, no sequence number | ELM H, POBD M |
| 07 | `07` | `47`, same layout as 03 | FD M |
| 06 supported | `06 00` | `46 00 FF A B C D`; bitmap starts at data byte 3 | FD M |
| 06 result | `06 TID` | `46 TID CID valHi valLo limHi limLo`; one line per component | FD M |
| 09 supported | `09 00` | `49 00 01 A B C D` | FD M |
| 09 message count | `09 01` | `49 01 05` (number of VIN messages) | WIKI M |
| 09 VIN | `09 02` | five lines `49 02 SEQ d d d d`, SEQ 01-05 | ELM H |

Details:

- **Mode 03 zeros:** `0000` pairs are padding, not DTCs. When no codes are stored an ECU may send all zeros or not answer (`NO DATA`). The second is **L**; do not report "no codes" from `NO DATA` without checking the `01 01` count.
- **Mode 06:** bit 7 of the CID byte is the limit type: 0 = limit is a **maximum** (fail if value > limit), 1 = limit is a **minimum** (fail if value < limit). Component = CID & 0x7F. freediag computes 16-bit values with `*255`; that looks like a bug, use `*256`. Scaling is manufacturer-defined per TID/CID; no Ford 2004 table was obtained, so show raw values and mark scaling unknown.
- **VIN:** 5 x 4 = 20 bytes; the first three are `00` padding, leaving 17 ASCII characters. Sort by SEQ and require 01-05 with no gap before decoding. Older vehicles may not support it (ELM).
- **DTC decode:** top 2 bits = P/C/B/U, next 2 = second character (0-3), then three hex digits. `01 33` = P0133, `D0 16` = U1016 (both ELM examples).
- **Negative responses:** ELM v2.1+ recognises `7F xx 78` (response pending). Layout of other `7F` replies on J1850 was not verified. Treat any `7F` line as a refusal and keep the raw bytes.
- **Multi-PID requests** are CAN only; send one PID per request. (ELM H)
- **Mode 04** clears codes, freeze frame and monitor results. The adapter does not ask for confirmation, so this project must block it above the transport. (ELM H)

## Readiness: `01 01` -> `41 01 A B C D`

| Byte | Bits |
|---|---|
| A | 7 = MIL commanded on; 6-0 = stored DTC count |
| B supported (1 = yes) | 0 misfire, 1 fuel system, 2 comprehensive components |
| B incomplete (1 = **not** complete) | 4 misfire, 5 fuel system, 6 components |
| B other | 3 = 0 spark / 1 compression ignition; 7 reserved |
| C supported, D incomplete (spark) | 0 catalyst, 1 heated catalyst, 2 evap, 3 secondary air, 4 A/C refrigerant (older) / gasoline particulate filter (newer), 5 O2 sensor, 6 O2 heater, 7 EGR (VVT added later) |

WIKI and FD agree except bit 4, where FD has the older name. For a 2004 vehicle use "A/C refrigerant". **M**

Worked example `41 01 81 07 65 04`: MIL on, 1 DTC; misfire/fuel/components supported and complete; C = 0x65 gives catalyst, evap, O2 sensor, O2 heater supported; D = 0x04 gives evap incomplete.

## Fixtures

Origin: **S** = data bytes printed in ELM datasheet. **D** = derived here from the formats above; synthetic, not captured. All PWM headers and CRCs are derived (computed with the verified CRC), including on rows marked S. Headers on, spaces on.

| Request | Response with `ATH1` | Data origin | Meaning |
|---|---|---|---|
| `0100` | `41 6B 10 41 00 BE 1F B8 10 32` | S | supported PIDs |
| `0101` | `41 6B 10 41 01 81 07 65 04 5E` | S | MIL on, 1 DTC, evap incomplete |
| `0101` | `41 6B 10 41 01 00 07 65 00 82` | D | MIL off, all complete |
| `0105` | `41 6B 10 41 05 7B 4A` | S | 83 C |
| `010C` | `41 6B 10 41 0C 1A F8 3D` | S | 1726 rpm |
| `03` | `41 6B 10 43 01 33 00 00 00 00 21` | S | P0133 + padding |
| `03` (2 lines) | `41 6B 10 43 01 33 03 01 04 20 BE` then `41 6B 10 43 04 42 00 00 00 00 B8` | D | P0133 P0301 P0420 P0442 |
| `03` | `41 6B 10 43 00 00 00 00 00 00 F6` | D | no codes |
| `07` | `41 6B 10 47 01 71 00 00 00 00 03` | D | pending P0171 |
| `020000` | `41 6B 10 42 00 00 7E 18 00 00 B1` | D | freeze PIDs 02-07, 0C, 0D |
| `020200` | `41 6B 10 42 02 00 01 33 35` | D | frame set by P0133 |
| `020C00` | `41 6B 10 42 0C 00 1A F8 00` | D | 1726 rpm; checksum really is 00 |
| `0600` | `41 6B 10 46 00 FF 80 00 00 00 18` | D | TID 01 supported |
| `0601` (2 lines) | `41 6B 10 46 01 01 00 20 00 80 F8` then `41 6B 10 46 01 81 00 90 00 80 33` | D | CID 01: 32 <= max 128, pass; CID 01: 144 >= min 128, pass |
| `0900` | `41 6B 10 49 00 01 F0 00 00 00 3A` | D | infotypes 01-04 |
| `0901` | `41 6B 10 49 01 05 94` | D | 5 VIN messages |
| `0902` line 1 | `41 6B 10 49 02 01 00 00 00 31 2F` | D | |
| `0902` line 2 | `41 6B 10 49 02 02 46 54 58 58 77` | D | |
| `0902` line 3 | `41 6B 10 49 02 03 30 30 58 31 B8` | D | |
| `0902` line 4 | `41 6B 10 49 02 04 34 58 58 30 BC` | D | |
| `0902` line 5 | `41 6B 10 49 02 05 30 30 30 30 01` | D | VIN `1FTXX00X14XX00000` (made up; check digit valid) |

Reference lines printed in ELM, **VPW**, usable as CRC tests: `48 6B 10 41 00 BE 3E B8 11 FA` and `48 6B 18 41 00 80 10 80 00 C0`.

ELM's own J1850 VIN example, headers off: `49 02 01 00 00 00 31` / `49 02 02 44 34 47 50` / `49 02 03 30 30 52 35` / `49 02 04 35 42 31 32` / `49 02 05 33 34 35 36` = `1D4GP00R55B123456`.

Fault cases to simulate (strings S, scenarios D): `SEARCHING...` before data; `SEARCHING...` then `UNABLE TO CONNECT` (key off); `NO DATA`; a data line ending `<DATA ERROR`; `LV RESET` mid-session; `STOPPED`; a flipped CRC; VIN line 3 missing; VIN lines out of order; replies from `10` and `18`; injected NULs; clone `ELM327 v1.5` answering `?` to `STI`.

## Open questions for the first real connection

1. Actual response header (`41 6B 10` expected) and whether a second ECU answers.
2. Whether this PCM supports mode 09 VIN, mode 06 and mode 02, and how it answers an unsupported request.
3. Whether the adapter supports PWM at all. A search excerpt of a Ford Truck Enthusiasts thread (page itself returned 403) says cheap clones often fail on it: https://www.ford-trucks.com/forums/1407524-elm327-the-dirty-little-secret.html **L**
4. Exact blank-line layout of the adapter's output.
