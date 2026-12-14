# Vgate vLinker FS USB: research for RangerDanger

Researched 2026-12-14. Nothing here was tested on the adapter or the truck: no adapter was connected, nothing was flashed or installed. Reading only.

**Evidence classes used on every claim**

- **VERIFIED**: I read it on the page or file named, and quote the wording.
- **SECOND-HAND**: a search-result summary, a forum snippet, or a retailer text that I could not open or that did not repeat the claim when I opened it.
- **UNVERIFIED**: my inference or general knowledge. Treat as a hypothesis to test.

No AT-command output in this file is a real capture. Where an example appears it is marked as an expectation.

---

```
+----------------------------------------------------------------------------------+
| GATING ANSWER                                                                    |
|                                                                                  |
| Does the vLinker FS USB support SAE J1850 PWM (ELM protocol 1)?                  |
|                                                                                  |
| PROBABLY YES IN FIRMWARE. NOT CONFIRMED ON A WIRE. DO NOT DECLARE IT GOOD UNTIL  |
| THE BENCH TESTS BELOW PASS. KEEP THE RETURN WINDOW OPEN.                         |
+----------------------------------------------------------------------------------+
```

**What is verified (primary, Vgate's own file).** I downloaded the official FS USB firmware package from Vgate's download center (`vLinker FS_USB_v2.3.04.zip`, dated 2024/12/03) and read its changelog `MIC3322_changelog.txt` (headed "MIC3322 ChangeLog(vLinker FS uses MIC3322 chip)"). The firmware has a PWM protocol implementation with a dated fix history:

- v2.2.64 (2021/05/28) "Bugs: PWM can only send 6 bytes OBD request."
- v2.2.78 (2021/10/30) "PWM protocol receiving data adds software filtering function."
- v2.3.04 (2024/11/23) "The PWM protocol supported 83.3Kbps." and "The VPW protocol supported 41.6Kbps."
- v2.2.70 and v2.2.68 list bugs for "STP21" (a protocol-number switching feature), so extra protocol modes exist beyond the plain ELM list.

So PWM is real, maintained firmware code, not a missing feature. That is more than a generic clone can show.

**What is second-hand.** A manuals.plus copy of the Vgate manual lists "SAE J1850-PWM, SAE J1850-VPW, ISO 9141-2, ISO 14230-4 (slow and fast), ISO 15765-4 (CAN) ..." for the FS USB. I could not open it (HTTP 403). The wording comes from a search summary, so it is SECOND-HAND. Vgate's own product page does NOT list protocols (VERIFIED: "does not list these protocols"; it only says it supports OBD2 standard vehicles).

**What is NOT confirmed, and why it matters.**

1. No source I could open shows a real J1850 PWM exchange on this model (no capture, no schematic, no wiring statement for pins 2 and 10).
2. The 2.3.04 line "PWM protocol supported 83.3Kbps" does not say whether the default for protocol 1 stays at the standard 41.6 kbit/s. The Ranger needs 41.6. Check with `ATDP` (see open questions).
3. SECOND-HAND, unopened-claim warning: a search snippet attributes to a FORScan forum user that an OBDLink EX and a vLinker FS USB "still failed to reach the PCM ... on early 1996 to 2003 PWM Networked PCM's" in FORScan. When I opened the thread (forum.forscan.org/viewtopic.php?p=97025) the replies I saw were about FEPS programming and "PWM 2 and 10 and ISO pin 7", and did not repeat that sentence. It also concerns FORScan's Ford-specific access, not plain J1979 reads, so it does not say the adapter cannot do generic OBD-II over PWM.

**On the "2.2.78" minimum.**

- VERIFIED: Vgate's product page (https://www.vgatemall.com/products-detail/i-19/, read 2026-12-14): for 2005-and-older vehicles it says to upgrade to "vLinker FS v2.2.78 version, or a newer version".
- VERIFIED (changelog): v2.2.78's only listed change is "PWM protocol receiving data adds software filtering function". Nothing in 2.2.78 mentions MS-CAN or FORScan. So the number is real and it gates **legacy PWM reception**, which is exactly our truck. It is not an MS-CAN gate.
- UNVERIFIED: the page ties "2005 and older" to firmware but does not say "PWM". The link to PWM is my reading of the changelog: older Fords (to about 2004) are the ones on PWM/SCP.
- Vgate's current FS USB firmware is v2.3.04 (VERIFIED, download center). Anything at or above 2.2.78 satisfies the page. Aim for 2.3.04.
- VERIFIED: v2.3.02 notes "Changed welcome string to print 'ELM327 v2.3'". So if `ATI` prints `ELM327 v2.3` the unit is at or above 2.3.02, which is at or above 2.2.78 (inference from two verified lines). If it prints something else, the firmware is older or the banner differs; do not conclude either way without `VTVERS` (see below).

**On HS/MS-CAN auto-switch.** VERIFIED (product page): "Automatic electronic switching ... allows FORScan to access all CAN buses simultaneously". This concerns the CAN pairs. Nothing I read says it touches pins 2 and 10. UNVERIFIED: I expect the J1850 transceiver path to be separate from the CAN switch; no schematic is public in what I read.

**Genuine ELM327 chip or not.** VERIFIED: it is not an ELM Electronics IC. The changelog is titled "vLinker FS uses MIC3322 chip", published by "chebotong Technology Co., Ltd" (Vgate's maker, per the file header). The v2.3.02 line says "Fully compatible with the ELM327 AT command set v2.3". So it is a Vgate-own MCU with ELM327-v2.3 emulation plus its own `VT*`/`ST*` commands. It is not a "fake ELM", it is a different implementation by the adapter's maker, with an ELM-style banner.

**Protocol completeness.** SECOND-HAND (manual list, unopened) for J1850 PWM, VPW, ISO 9141-2, ISO 14230-4, ISO 15765-4, J1939, MS-CAN. VERIFIED partial from changelog: KWP1281 (v2.3.04), ISO15765, ISO/KWP baud 1200 to 500 kbit/s (v2.2.70), CAN to 1 Mbit/s (v2.2.92), PWM, VPW. VERIFIED absence: the changelog says nothing negative.

**Bottom line for the owner.** Keep the packaging and return window until the bench tests in "Open questions" pass: ATI/VTVERS firmware, ATDP says "SAE J1850 PWM", ATRV sane on truck power, and a `0100` on the truck gets `41 00 ...`. If `0100` returns `UNABLE TO CONNECT`/`NO DATA`/`BUS ERROR`/`FB ERROR` on the truck with the key ON and ATRV near 12 V, and a known-good adapter (OBDLink EX, per the buying guide) gets answers on the same truck, return it. That sequence cannot be decided from documents.

---

## 1. Sources and access

| # | Source | URL | Accessed | Result |
|---|---|---|---|---|
| S1 | Vgate product page, vLinker FS USB | https://www.vgatemall.com/products-detail/i-19/ | 2026-12-14 | Opened. |
| S2 | Vgate download center | https://www.vgatemall.com/downloadcenter | 2026-12-14 | Opened. Lists `vLinker FS_USB_v2.3.04.zip` (2024/12/03) and `vLinker_FS_BT_2.3.24.zip` (2026/08/10). It lists no manual or release notes for FS. |
| S3 | Official FS USB firmware package (zip from S2 link, 2,992,894 bytes) | https://www.vgatemall.com/api/web/download/?files=/u_file/fileUpload/2024-12/03/2024120365075.zip | 2026-12-14 | Downloaded and listed. Read only `MIC3322_changelog.txt` and `vLinker Series upgrade manual.pdf`. Did NOT run or flash anything; the `.exe` and the driver zip were not extracted. Contents: `CDM21228_Setup.zip`, `MIC3322_changelog.txt`, `vLinker Series upgrade manual.pdf`, `vLinkerFwUpdater v4.0.exe`, `vLinker_FS_v2.3.04.txt` (hex image). |
| S4 | Vgate FAQ | https://www.vgatemall.com/faq | 2026-12-14 | Opened. No FS USB protocol, baud or AT answers. |
| S5 | ELM327 datasheet (ELM327DSL, v2.3, 98 pages) | https://www.elmelectronics.com/wp-content/uploads/2020/05/ELM327DSL.pdf | 2026-12-14 | Fetched as PDF, converted locally with `pdftotext`. Quoted below with page cues. |
| S6 | FORScan home | https://forscan.org/home.html | 2026-12-14 | Opened. Does not mention the vLinker FS USB. Says "Thus we do not recommend any "ELM327" anymore" and lists MS CAN as "only for J2534-2, CANtieCAR, OBDLink EX/MX/MX+, ELS27 or modified ELM327". |
| S7 | FORScan forum, "Recall of vLinker FS USB from the list of recommended adapters" | https://forum.forscan.org/viewtopic.php?p=101597 | 2026-12-14 | Opened page 3 of the thread only; first post not seen. |
| S8 | Cyanlabs community, "ForScan no longer recommends vLinker USB (Resolved)" | https://community.cyanlabs.net/t/forscan-no-longer-recommends-vlinker-usb-resolved/17110 | 2026-12-14 | Opened. |
| S9 | Cyanlabs community, "Updating Firmware and Initial Setup - Vgate vLinker FS in FORScan" | https://community.cyanlabs.net/t/updating-firmware-and-initial-setup-vgate-vlinker-fs-in-forscan/5539 | 2026-12-14 | Opened. Third-party guide. |
| S10 | FORScan forum thread on vLinker FS and J2534 | https://forum.forscan.org/viewtopic.php?p=97025 | 2026-12-14 | Opened. |
| S11 | manuals.plus copies of the Vgate manual (B0C3B11S7F, B0DJSYGZ58, B0CZ92SLDY), device.report copy | https://manuals.plus/asin/B0C3B11S7F, https://device.report/manual/7163162 | 2026-12-14 | **HTTP 403, could not open.** Only search-result summaries seen: SECOND-HAND. |
| S12 | Two web searches (general) | n/a | 2026-12-14 | Used only to find S2, S7 to S11. Snippets are SECOND-HAND. |
| S13 | FTDI VCP driver page | https://ftdichip.com/drivers/vcp-drivers/ | not opened | Not fetched (the repo's earlier link check recorded FTDI's site as 403 to automation). Anything about FTDI below is general knowledge or from S9. |
| S14 | Repo files | `docs/research/HARDWARE-COMPARISON.md`, `src/rangerdanger/safety.py`, `src/rangerdanger/links/serial_link.py`, `src/rangerdanger/collector.py` | 2026-12-14 | Read. |

A note on S5: page numbers in this file are approximate (taken from the converted text's page footers, which sometimes sit a page away from the passage). Search the PDF for the quoted wording rather than trusting the number.

A note on S3: the changelog is the strongest evidence in this document. It is the vendor's own release history, but it is terse and describes code changes, not wire-level test results.

---

## 2. Genuine identification

| Check | Expectation | Class |
|---|---|---|
| `ATI` banner | Firmware at or above 2.3.02 prints `ELM327 v2.3` (changelog v2.3.02: "Changed welcome string to print 'ELM327 v2.3'"). Earlier firmware prints some other `ELM327 v...` string; I found no source for which. | VERIFIED for 2.3.02+; UNVERIFIED for earlier. |
| `AT@1` | ELM datasheet default is `OBDII to RS232 Interpreter` (datasheet p.30: "The default text is `OBDII to RS232 Interpreter'"). What the vLinker answers is not documented in anything I opened. | VERIFIED (ELM default); UNVERIFIED (vLinker). |
| `AT@2` | ELM returns `?` if no identifier was set (datasheet p.30). Vendor behaviour unknown. | UNVERIFIED. |
| `VTVERS` | Vgate command. Changelog v2.2.62: "Modified VTVERS reply string". Probably prints the true firmware version. This is a manual terminal command only: it is not on our allowlist and must stay off it. | VERIFIED existence; UNVERIFIED output. |
| `STI` | Vgate added ST* commands (changelog v2.2.58 lists STPO, STPC, STPTO, STFBA, ... etc.). Whether `STI` is one of them is not stated. | UNVERIFIED. |
| USB descriptor | FTDI bridge (see section 3). Expect manufacturer string containing `FTDI` on Windows. | S9 for FTDI use; the manufacturer string is UNVERIFIED. |
| Packaging and label | Vgate's own page title: "Vgate vLinker FS OBD2 USB Adapter for FORScan HS/MS-CAN Auto Switch" (S1 and the purchase listing). USB 2.0 data cable; the "V2" cable is mentioned in the FAQ. | VERIFIED text of the page, UNVERIFIED for physical look. |
| Counterfeits | I found no primary source on how to tell a counterfeit vLinker. If the `ATI`/`VTVERS` banner is `ELM327 v1.5` or `v1.4b`, the firmware does not match what Vgate describes for FS, so suspect a counterfeit or a very old firmware. That is an inference. | UNVERIFIED. |
| Firmware updater accepts it | If the official updater (S3) refuses the image or the device, do not push on. Document only, never flash from this repo. | UNVERIFIED. |

The genuine-vs-clone distinction in the ELM327 sense is moot: it is not an ELM IC (see the gating answer). The practical question is "is it a real Vgate FS (MIC3322 + FTDI) or a counterfeit sold under that name". No primary source helps there.

---

## 3. Windows USB driver

- **Chip family.** SECOND-HAND (search summary of the manual) and VERIFIED (S9): FTDI virtual COM port. S9: "you must install the latest FTDI Virtual COM Port Drivers and update the adapter firmware". The Vgate firmware zip (S3) contains a file named `CDM21228_Setup.zip`, which fits FTDI's CDM driver naming (2.12.28; inference from the file name). S9 says that package "includes Windows 7 through 11 drivers" and names FTDI's own `CDM212364_Setup` as current "as of July 2022" (that page is a 2022 guide; a newer FTDI release may exist).
- **Official download page.** FTDI VCP page https://ftdichip.com/drivers/vcp-drivers/ (not opened; it blocks automation). Manual text per the search summary: choose "DRIVERS", then "VCP Drivers".
- **Driver signing.** UNVERIFIED. FTDI's CDM packages are normally WHQL-signed, so Windows 11 should accept them. Not confirmed here.
- **USB 3.0 trouble.** VERIFIED (S4): "Some USB 3.0 ports may have compatibility issues and cannot recognize the vLinker FS USB 2.0 ports." Workaround: a USB hub or the V2 data cable ("vLinker FS USB data cable v2 version solves some USB 3.0 compatibility issues").
- **The 2025 compatibility episode.** VERIFIED from S7 (Vgatemall post, 2025-03-05): "For products manufactured before February 7, 2025, they can currently only be used with a USB hub to ensure compatibility with certain MSI computers." Products after 2025-02-07 got upgrades. S7 also has a Surface Laptop 7 report ("mine doesn't work on it", 2025-03-01). So the FORScan de-listing (2025-02-05) is about USB host compatibility, not J1850. This unit was bought around 2026-12, so it should be post-fix, but that is UNVERIFIED. If the PC does not enumerate it, use a USB 2.0 hub first.
- **Expected Windows names.** UNVERIFIED (general FTDI behaviour): Ports: `USB Serial Port (COMn)`; Universal Serial Bus controllers: `USB Serial Converter`.
- **VID/PID.** Not found in any source I could open. FTDI's vendor ID is 0403. The PID depends on the FTDI bridge: 6001 (FT232R), 6015 (FT-X), 6010 / 6011 / 6014 for others. UNVERIFIED which one Vgate used. The owner can read it from Device Manager, Details, Hardware Ids. For `discover()`: match VID `0403` and prefer, but do not require, a manufacturer/description with "FTDI" and a product string containing "vLinker" if any. Do not assume `6015`; the repo's OBDLink EX note says that is the generic FT-X ID (see HARDWARE-COMPARISON.md), so a VID/PID match alone cannot tell a vLinker from an OBDLink EX or an Arduino. Use ATI/STI after opening to tell them apart.

---

## 4. Firmware update (document only; we never flash)

- **Tool.** VERIFIED (S3): `vLinkerFwUpdater v4.0.exe`, in the official package, with the image `vLinker_FS_v2.3.04.txt`. The in-package `vLinker Series upgrade manual.pdf` reads, in full: "2. Select device type ... 2> vLinker USB select port number, vLinker FS default baud rate(115200) 3. Select update file 4. Start Update 5. Update completed, Power cycle the device to work *If the upgrade fails, power cycle the device and upgrade again."
- **Third-party guide (S9, older v2.2.86).** Install FTDI drivers; extract the package to its own folder; connect; open `vLinkerFwUpdater`; select the COM port; baud `115200`; select the `.txt`; click Update; power cycle; exit. Warning: "Ensure you update using a computer with a reliable power source."
- **Latest FS USB image.** v2.3.04 (S2, 2024/12/03). The BT image on the same page is a different product.
- **Chip behind it.** MIC3322 (S3 changelog). Risk if interrupted: UNVERIFIED. v2.2.58 note: "The user EEPROM content function can be modified when updating", which implies stored settings can be changed or kept across updates.
- **Our policy.** The software never flashes. If the owner chooses to update, do it on a bench PC, not in the truck, then re-run the bring-up checks.

---

## 5. Serial rates and ATBRD

| Fact | Evidence |
|---|---|
| Default baud **115200** | VERIFIED: Vgate `vLinker Series upgrade manual.pdf` in S3: "vLinker USB select port number, vLinker FS default baud rate(115200)". S9 also uses 115200. |
| Maximum | VERIFIED (S1): "achieves 3Mpbs transfer rate and highest 3Mhz baud rate" (sic). FTDI VCP can run that high; whether any rate above 115200 works reliably with this firmware is UNVERIFIED. |
| Baud is changeable by a `VT` command | VERIFIED (changelog v2.2.58): "Added VTPBRD; VTPBR baud command." v2.2.92: "Add the function of restoring the serial baud rate to the default value." So a previous program might have left a non-default rate. Which rate persists across a power cycle is not stated. UNVERIFIED. |
| ELM `ATBRD hh` | ELM datasheet p.13 and p.53 to 54: divisor `hh`, rate "4000 divided by the divisor"; replies `OK`, switches rate, waits 75 ms (ATBRT), sends the `ATI` string, expects CR; "AT WS will not affect the chosen RS232 baud rate"; "AT Z ... any baud rate that was set with the AT BRD command will be lost". Whether the vLinker implements `ATBRD` is not documented in what I read; the v2.3.02 note "Fully compatible with the ELM327 AT command set v2.3" suggests yes. UNVERIFIED. |
| Is it moot over USB? | Mostly yes. At 115200 the line rate is far above J1850 PWM demand (41.6 kbit/s bus, ~5 to 50 requests/s). Do not use `ATBRD`: it is not on the allowlist and no gain is needed. |
| 38400 / 9600 | ELM327 default is 38400 (datasheet p.53: "The default configuration for the ELM327 typically provides a data rate of 38400 baud"; some are 9600 via pin). For the vLinker FS USB the documented default is 115200. Opening at 38400 or 9600 should simply produce no valid answer (garbage or silence), UNVERIFIED. |
| 500000 | No source mentions 500000 for this product. UNVERIFIED. Open only if the owner knows a previous tool set it. |

Our code: `BAUD_RATES = (115200, 38400, 9600)` in `links/serial_link.py` puts 115200 first, which matches Vgate's documentation. Keep it. A long probe fall-through is bounded: each probe is ATZ (2.5 s) twice per rate.

---

## 6. Identification and vendor commands

| Command | ELM327 datasheet | vLinker FS expectation | On allowlist |
|---|---|---|---|
| `ATZ` | Full reset, ~800 ms to the banner (datasheet p.31/timing table: "Reset time AT Z 800 msec"). Echo back to default on. Loses ATBRD baud. | Same, banner `ELM327 v2.3` on 2.3.02+ (VERIFIED, changelog). | yes |
| `ATWS` | Warm start; keeps the ATBRD baud. | Not confirmed. | yes |
| `ATD` | Defaults. | Not confirmed. | yes |
| `ATI` | Prints the version ID. | See section 2. | yes |
| `AT@1`, `AT@2` | Description / identifier (p.30). | Not confirmed. | `AT@1` yes; `AT@2` no. |
| `ATRV` | Reads voltage at "pin 2" of the IC through a 1:5.7 divider, "uncalibrated accuracy of typically about 2%" (p.20). | The vLinker has its own ADC; accuracy not documented. Reply shape expected `12.4V`. UNVERIFIED. | yes |
| `ATDP`, `ATDPN` | Protocol name / number; number gets an `A` prefix if auto is on (p.21). | Expected `SAE J1850 PWM` and `1` after a good `ATTP1`; the collector already strips the `A`. UNVERIFIED for the vLinker. | yes |
| `STI`, `STDI` | Not ELM327 commands; STN-family (OBDLink) commands. | The vLinker has `ST*` commands (changelog) but whether `STI`/`STDI` exist is unknown. If not, an ELM-style `?` is expected. The collector already treats `?` in `STI` as "no STN" (`collector.py` line 107). | yes |
| `VTVERS` | n/a | Vgate-specific, exists (changelog 2.2.62). Never send from the app. | **no, keep out** |

**What a non-STN adapter answers to ST commands.** ELM datasheet p.91: "`?` This is the standard response for a misunderstood command received on the RS232 input." The vLinker has partial STN-like commands, so it may answer `STI` with text. Either is acceptable; neither is safe to treat as OBDLink-compatible. Do not use STN-specific behaviour (`STPX`, `STBR`, etc.) on this adapter.

---

## 7. Protocol discovery and bus risk

- **Datasheet facts (VERIFIED, p.27 to 29).** `AT SP h` "set the ELM327 for operation using the protocol specified by 'h', and to also save it as the new default". Protocol 1 is "SAE J1850 PWM (41.6 kbaud)", 2 is VPW 10.4 kbaud, 6 to 9 are CAN. "AT TP h ... identical to the SP command, except that the protocol that you select is not immediately saved in internal EEPROM ... Note that if the memory function is enabled (AT M1), and this new protocol that you are trying is found to be valid, that protocol will then be stored in memory as the new default." The memory function is on by default when pin 5 is high (p.22).
- **So the allowlist is right to carry `ATTP1` and `ATM0`, and not `ATSP1`.** Note the brief for this task said "we force ATSP1 only"; the code actually sends `ATTP1` (`collector.py` line 92), and `ATSP1` is not on the allowlist. That is the safer choice. Send `ATM0` before `ATTP1` (the collector's `_init_adapter` does) so a valid answer does not store protocol 1 in EEPROM on a genuine ELM; whether the vLinker honours `ATM0` for this is UNVERIFIED.
- **A fixed protocol that fails does not search.** Datasheet p.28: "If another protocol (other than 0) is selected ... that protocol will become the default, and will be the only protocol used ... Failure to initiate a connection in this situation will result in a response such as 'BUS INIT: ...ERROR', and no other protocols will be attempted." This is the ELM behaviour; vLinker behaviour is UNVERIFIED but its changelog says "Fully compatible".
- **The risk case.** If a previous program (FORScan, a phone app) left the stored protocol at Auto, then after `ATZ` the next OBD request would search protocols. Our flow sends `ATTP1` before the first `0100`, so no request goes out in Auto. VERIFIED by reading `collector.py` lines 86 to 93. This depends on the order staying that way; `ATTP0`/`ATSP0`/`ATSP A..` must remain forbidden (`safety.py` comment already says so).
- **Do not use `ATSP0` as a "reset protocol" step.** The datasheet says that `AT SP 0` is the common reset-to-search idiom; the ELM327 then searches on the next request (p.28).
- The vLinker also has "STP21/STP23" style protocol modes (changelog). Those are not on the allowlist and must stay off it.

---

## 8. Response format and timing

All ELM datasheet references are VERIFIED (S5); vLinker behaviour is "expected same" (UNVERIFIED) unless marked.

| Topic | Fact |
|---|---|
| Prompt | `>` after every command. Replies end in CR, optionally LF (datasheet p.8; `ATL0` turns LF off). |
| Echo | `E1` default. Our link relies on it (the check compares the typed command with the echo). `ATZ` resets echo to on. |
| Errors | `?` (misunderstood), `NO DATA`, `UNABLE TO CONNECT`, `BUS BUSY`, `BUS ERROR`, `CAN ERROR`, `FB ERROR`, `DATA ERROR`, `BUFFER FULL`, `LV RESET`, `STOPPED`, `SEARCHING...`, `BUS INIT: ...` (datasheet pp.91 to 93). |
| vLinker-specific | Changelog v2.2.76: "The alarm prompt string of insufficient space when receiving CAN format is changed from 'BUFFER FULL' to 'BUFFER SMALL'." v2.2.84: "Fix the problem that 'BUF SMALL' appears continuously." So the vLinker can print `BUFFER SMALL` / `BUF SMALL`, not just `BUFFER FULL`. **Check `protocol/obd.py` handles these strings as errors.** (I did not audit that file.) |
| `NO DATA` timeout | ELM default `ATST` 0x32 = 50 x 4.096 ms = about 205 ms (datasheet p.56 "32 (205 msec)"), with adaptive timing (`ATAT1` default) adjusting it. Vgate changelog v2.2.58: "Change the PTOT (REQ) timeout for ISO to 5 seconds, and 1 second for other protocols", so the vLinker has a separate whole-request timer, about 1 s outside ISO. Our `GuardedTransport` default 2 s sits above that. |
| J1850 PWM reply times | Datasheet gives only a J1850 **VPW** example: engine 4 ms, transmission 58 ms (p.34). FORScan numbers quoted in HARDWARE-COMPARISON.md (20 to 40 ms) are for OBDLink. No vLinker figures found. Measure on the bench. |
| `ATAT1` | Adaptive timing on (p.34). Allowlisted. |
| `ATST32`/`ATST64` | Hex 32 (205 ms) / 64 (410 ms). Allowlisted. |
| PWM acknowledges | Datasheet p.34: "Some protocols (like J1850 PWM) require an acknowledgement from the ELM327 for every message sent". The app must not use the `01 00 N` response-count suffix (the safety regex does not allow it). |
| CAN auto-format `CAF` | CAN only (datasheet p.14). Not relevant to PWM. We do not send `ATCAF`. |
| `ATH1`, `ATS1`, `ATL0` | Header on gives the ECU header bytes (PWM e.g. `41 6B 10 ...` style, UNVERIFIED) so the module address can be read; spaces on and linefeed off are what the collector sends. |
| Buffers | VERIFIED (S1): "the OBD request size is up to 4128 bytes, and the serial buffer is 8192 bytes". ELM327 itself has a 512-byte transmit buffer (datasheet p.91). Our `serial_link` aborts at 8192 bytes without a prompt, which happens to equal the vLinker figure. |
| Long messages | `ATAL` allowed (it is on the allowlist). |

---

## 9. Connection recovery

- **USB unplug.** The FTDI port disappears, `pyserial` raises `SerialException`; the link maps that to `LinkError` (`serial_link.py` line 94). Reconnecting means a fresh `ATZ` and re-send of `ATM0 ATL0 ATS1 ATH1 ATAT1 ATTP1`. Behaviour of Windows re-enumeration (new COM number or same) is UNVERIFIED; FTDI normally remembers the port by serial number, but I did not check.
- **Port contention.** `exclusive=True` in `serial_link` (Windows opens COM ports exclusively anyway). If FORScan has the port, `SerialException: ... Access is denied` appears and the link reports "the adapter ..." errors. Both cannot use the adapter at once. UNVERIFIED for this error text.
- **Sleep and wake.** Datasheet: the ELM327 has Low Power mode after inactivity (`ACT ALERT`, `LP ALERT`, p.91 to 92). The vLinker has a sleep: changelog v2.2.64: "Enter the console program immediately after waking up from sleep" and "Two carriage return characters are missing before the wake character"; v2.2.58: "USB device indicator turns off after sleep." So a sleeping vLinker may drop or ignore the first character(s). Our echo verification already turns that into "nothing was sent to the truck" (`_await_echo`), which is the right outcome. Treat the first failed echo after a long idle as a wake-up, close, reopen and re-init. UNVERIFIED how long idle must be.
- **`ATZ` vs `ATWS`.** Datasheet: both are full resets; `ATWS` skips the lamp test and keeps the `ATBRD` baud; `ATZ` returns the baud to default (p.30 to 31). With a fixed 115200 and no `ATBRD`, they behave the same for us. Use `ATZ` at connect (the probe does) and `ATZ` or `ATWS` after `LV RESET`.
- **`LV RESET`.** Datasheet: the chip "performs a full reset, and then prints LV RESET ... exactly the same as an AT Z" (p.92) so settings revert (echo on, headers off, protocol back to stored default). The collector re-initialises on `low_voltage_reset` (`collector.py` lines 77 to 82). Whether the vLinker prints `LV RESET` is UNVERIFIED; it may reboot silently, in which case the first symptom is a lost echo or a `?`. The collector also keys on the text `"ELM327"` appearing in an error string, so a silent reset that re-prints `ELM327 v2.3` is caught.

---

## 10. FORScan interoperability and persistent settings

- **What FORScan says (VERIFIED, S6, forscan.org/home.html).** "Thus we do not recommend any "ELM327" anymore"; "FORScan will continue to support ELM327 adapters"; "some new functionality may be limited or refuse to work on outdated adapters". The page does not name the vLinker FS USB.
- **De-listing.** VERIFIED (S8, post of 2025-02-16): "ForScan pulled the vLinker USB off their recommend list 5 Feb, 2025"; "This is resolved with FORScan 2.4.17 and 2.3.65" (2025-02-25), but the replies disagree, one saying the USB model's status is unchanged and that it will likely stay off the list "until Vgate resolves the issues." VERIFIED (S7): Vgate's fix statement for production after 2025-02-07 (see section 3). So the recall matches a USB chip compatibility problem, not PWM. Vgate's own page still says "recommended by FORScan" (VERIFIED), which conflicts with FORScan's list; trust FORScan's list.
- **FEPS.** VERIFIED (S1): "Support FEPS 18V programming voltage output". The vLinker FS can drive a programming voltage on the OBD connector. We never request it, and nothing in our allowlist can. But it means this adapter has hardware that can put 18 V on a pin when a programming tool asks; our code cannot ask. Fine.
- **Does FORScan change stored settings?** Not documented anywhere I could read. UNVERIFIED. For ELM-style adapters the settings that persist are `ATSP` (default protocol, EEPROM) and `ATPP` programmable parameters (datasheet p.60 to 61 area, `PP 0C` baud divisor etc). If FORScan stores `ATSP`, we override with `ATTP1`. If it changed the baud (`VTPBR`), our 115200 probe could fail; the 38400/9600 fall-back would not rescue it. Mitigation: if all three bauds fail, tell the owner to power cycle and try FORScan once, or unplug and replug (the changelog says there is a "restoring the serial baud rate to the default value" function from v2.2.92, UNVERIFIED how triggered).
- **Port sharing.** Only one program at a time. Close FORScan fully (not minimised) before starting RangerDanger.

---

## 11. Known quirks and defects (all unconfirmed unless noted)

| Item | Evidence |
|---|---|
| USB 3.0 / some MSI and Surface hosts do not enumerate | VERIFIED (S4, S7). Use a hub or the V2 cable. |
| PWM 6-byte request limit (fixed in 2.2.64) | VERIFIED (changelog). Our requests are at most 3 data bytes, so unaffected on any firmware at or above 2.2.64. |
| PWM receive noise filtering (added 2.2.78) | VERIFIED (changelog). This is the reason for the "2.2.78 or newer" advice, in my reading. |
| `ISO` returns `NO DATA` after a busy signal (fixed 2.2.64) | VERIFIED (changelog). Not our protocol. |
| `STP21` / `STP23` switching bugs (fixed 2.2.86), `STP21` short reply bug (2.2.70) | VERIFIED. Shows the product has had protocol-switching bugs; re-check after firmware change. |
| `ATRV` accuracy | Not documented. Expected a few percent, UNVERIFIED. Compare with a multimeter at the OBD port. |
| Voltage sag / reset on engine crank | Not documented for this model. The generic risk is real (datasheet p.92 `LV RESET`). UNVERIFIED for the vLinker; log `ATRV` during a crank test. |
| USB power draw | Not published in what I read (S1 says "Current: not listed"). HARDWARE-COMPARISON.md also has "Not found". |
| J1850 PWM wiring on cheap adapters | HARDWARE-COMPARISON.md says generic ELM327 clones often do not wire pins 2 and 10. The vLinker has maintained PWM firmware (verified), so a wired transceiver is likely but not proven. UNVERIFIED. |
| Support contact | support@vgate.com.cn (VERIFIED, S4). |

---

## 12. Recommended read-only bring-up sequence for our software

This is what the collector already does (`collector.py` lines 86 to 114), with the allowlist status checked against `safety.py`.

| Step | Command | Why | On allowlist |
|---|---|---|---|
| 1 | open port at 115200, 8N1 | Vgate's documented default (VERIFIED). | n/a |
| 2 | `ATZ` (unverified echo; the one exception in `serial_link._probe`) | Reset to known defaults: echo on, headers off, linefeeds on, adaptive on. Expect a banner containing `ELM327`. | yes |
| 3 | `ATM0` | Do not let a successful protocol be stored (ELM datasheet p.22/28). | yes |
| 4 | `ATL0` | Linefeeds off, simpler parsing. | yes |
| 5 | `ATS1` (or `ATS0`) | Spaces on is the current choice; `ATS0` is also allowlisted. Either is fine if the parser handles both. | yes |
| 6 | `ATH1` | Headers on so source addresses are visible (the collector uses them for the module list). | yes |
| 7 | `ATAT1` | Adaptive timing on. | yes |
| 8 | `ATI`, `AT@1`, `STI`, `STDI` | Identify. Record the answers; do not decide behaviour on them except to flag a non-ELM banner. | yes |
| 9 | `ATRV` | Check supply: refuse to claim "truck did not answer" if it reads about USB-only voltage (the collector uses less than 6 V). | yes |
| 10 | `ATTP1` | Select J1850 PWM without storing it (datasheet p.29). | yes |
| 11 | `ATDP` / `ATDPN` | Verify the adapter says `SAE J1850 PWM` and `1`, not `AUTO`. The collector reads `ATDPN` after the first `0100`. | yes |
| 12 | `0100` | First read-only request. | yes (PID support) |

`ATE1` is not on the allowlist and is not needed because `ATZ` restores echo on. `ATH0`, `ATE0`, `ATCAF*` are absent on purpose. `ATSP1` is absent and should remain absent.

**Commands to NEVER send (and who blocks them).** All blocked today by the allowlist unless noted:

- `ATPP ...` (any programmable-parameter write; datasheet `PP xx SV yy`, `PP xx ON`): changes EEPROM.
- `ATSP n`, `ATSP0`, `ATSP A..`, `ATTP0`, `ATTP A..`: stored default or auto-search (transmits on other buses).
- `ATMA`, `ATMR`, `ATMT`, `ATBI`, `ATCEA`, `ATSH`, `ATWM`, `ATSW`, `ATBRD`, `ATBRT`, `ATLP`, `ATCV`: not needed or change state.
- Any vendor `VT*` or `ST*` write commands (`VTPBR` changes serial baud, `VTISOSI/VTISOFI` initiate ISO/KWP, `STPO`/`STPC` open/close protocols, `STP21/23`): off the allowlist. `VTVERS` is also off; use only by hand.
- Firmware or bootloader entry, anything from `vLinkerFwUpdater`: never from this repo.
- Mode `$04`, `$05`, `$08`, `$22` and others (already excluded by `safety.py`).

---

## 13. What the adapter profile should contain

Machine-friendly. All of it assumes we confirm items marked "check" on the physical adapter.

```yaml
profile: vgate-vlinker-fs-usb
status: research-only    # promote after the bench tests below pass
usb:
  vid: "0403"            # FTDI (VERIFIED driver vendor via S9; descriptor itself UNVERIFIED)
  pid_candidates: ["6001", "6015", "6010", "6014"]   # UNVERIFIED; owner reads the real one
  manufacturer_regex: "(?i)ftdi"
  product_regex: "(?i)(vlinker|usb serial|ft232|ft231)"
  description_windows: "USB Serial Port (COMn)"      # UNVERIFIED
  note: "VID/PID alone cannot tell it from an OBDLink EX or an Arduino; confirm with ATI/STI after open."
serial:
  baud_candidates: [115200]        # Vgate default (VERIFIED). 38400, 9600 as fallback only.
  data: 8N1
  flow: none
  never_change_baud: true          # no ATBRD, no VTPBR
banner_regex:
  ati: '(?i)ELM327\s+v\d+(\.\d+)?'       # firmware >= 2.3.02 prints "ELM327 v2.3"
  at1: '(?i)(vlinker|vgate|OBDII to RS232 Interpreter)'   # UNVERIFIED
  sti_unsupported: '^\?$'
  dp_pwm: '(?i)SAE J1850 PWM'
  dpn_pwm: '^A?1$'
voltage:
  command: ATRV
  reply_regex: '^\s*(\d{1,2}(\.\d)?)\s*V?\s*$'
  usb_only_threshold_v: 6.0          # existing collector rule
unsupported_command_behavior:
  reply: "?"                          # ELM327 datasheet p.91
  treat_as: "adapter lacks the command, not a vehicle fault"
error_strings:                        # treat each as comm error, never as healthy
  - "NO DATA"
  - "UNABLE TO CONNECT"
  - "BUS ERROR"
  - "BUS BUSY"
  - "FB ERROR"
  - "DATA ERROR"
  - "<DATA ERROR"
  - "CAN ERROR"
  - "BUFFER FULL"
  - "BUFFER SMALL"     # vLinker wording (changelog 2.2.76)
  - "BUF SMALL"        # (changelog 2.2.84)
  - "LV RESET"
  - "STOPPED"
  - "ERR"
  - "SEARCHING"       # must not appear on a fixed ATTP1; if it does, stop
timing:
  reply_timeout_s: 2.0
  no_data_timeout_default_ms: 205   # ELM ATST 32 (UNVERIFIED on vLinker)
  adapter_request_timer_s: 1        # changelog 2.2.58, "other protocols"
  buffer_bytes_serial: 8192         # VERIFIED (S1)
  buffer_bytes_obd_request: 4128    # VERIFIED (S1)
quirks:
  - "first character after sleep may be lost; echo check must catch it and reconnect"
  - "USB 3.0/some hosts fail to enumerate; use a USB 2.0 hub or the V2 cable"
  - "firmware must be >= 2.2.78 for 2005-and-older vehicles; 2.3.04 is current (S2)"
  - "stored default protocol may have been left by FORScan; always ATTP1 before first request"
  - "PWM 83.3 kbit/s mode exists in 2.3.04; verify ATDP/ATDPN reports 41.6-kbit/s PWM before trusting data"
bringup: [ATZ, ATM0, ATL0, ATS1, ATH1, ATAT1, ATI, AT@1, STI, ATRV, ATTP1, ATDP, ATDPN, "0100"]
forbidden_always: [ATPP, ATSP, ATTP0, ATMA, ATSH, ATBRD, ATWM, ATLP, "VT*", "ST*writes", firmware]
```

---

## 14. Open questions only the physical adapter can answer

Run these **by hand in a terminal program (PuTTY, serial, 115200 8N1, CR line end)**, adapter on the bench with no truck first, then on the truck with the key ON. Do not run the vendor updater. Do not send anything not listed. These commands are all adapter-local, except `0100`, which transmits on the PWM bus only once `ATDP` has confirmed PWM.

| # | Command | What an answer means |
|---|---|---|
| 1 | `ATZ` | A banner containing `ELM327` and a version. `ELM327 v2.3` means firmware at least 2.3.02 (changelog). A different banner: write it down; firmware may be older or counterfeit. |
| 2 | `ATI`, `AT@1`, `AT@2` | Record verbatim. `?` for `AT@2` is normal for ELM. |
| 3 | `VTVERS` (by hand only) | Likely the true firmware version (changelog 2.2.62). Needs at least 2.2.78. If lower, update on a bench PC or return. |
| 4 | `STI`, `STDI` | `?` = no STN set; text = the vLinker's own. Either is fine; tells us what `caps.adapter.stn` will show. |
| 5 | `ATRV` on USB only | USB 5 V-ish reading with no truck (the collector expects below 6 V = not seated). On the truck, compare with a multimeter at the battery; expect a few percent. |
| 6 | `ATD` then `ATM0` then `ATTP1` then `ATDP` and `ATDPN` | `ATDP` must say `SAE J1850 PWM` and `ATDPN` must say `1`. If it says `AUTO` or a different protocol, `ATTP1` did not take. If the name shows 83.3 kbit/s, the default may have changed (changelog 2.3.04); do not use on the Ranger until a PWM 41.6 mode is confirmed. |
| 7 | Power cycle (unplug and replug), `ATZ`, `ATDPN` | If it still says `1`, `ATM0` plus `ATTP1` still stored the protocol, i.e. this firmware does not honour "try" semantics. That is harmless for us (we only ever select 1) but means FORScan will find protocol 1 stored. If `A..`, memory not persisted: expected. |
| 8 | On the truck, key ON, engine OFF: `ATTP1`, `0100` | `41 00 ...` (with headers on, a header first) = PWM works end to end. `UNABLE TO CONNECT` / `BUS INIT: ...ERROR`/`NO DATA`/`FB ERROR`/`BUS ERROR` = no answer; check `ATRV` is near 12 V and the adapter is seated first. If `ATRV` is good and an OBDLink EX works on the same truck, return the vLinker. |
| 9 | Same, `0105`, `010C` | Confirms real PID data and the reply time. Note typical latency; compare with HARDWARE-COMPARISON.md's 20 to 40 ms figure. |
| 10 | Leave idle 5+ minutes, then `ATI` | If the first characters are lost or a wake sequence appears (changelog hints at one), our reconnect-on-failed-echo path is exercised. |
| 11 | Device Manager: Ports and Details, Hardware Ids | The real VID/PID and the product/manufacturer strings for `discover()`. Fill the profile above. |
| 12 | Open the port at 38400, then `ATZ` | Expected silence or garbage (default is 115200). If it answers at 38400, a previous owner or tool changed the baud; record it. |
| 13 | After FORScan has connected once, re-do steps 1, 6, 7 | Shows what FORScan leaves behind (stored protocol, baud). |

Report each answer verbatim in the repo. None of these answers changes the allowlist.

---

## 15. Things I could not settle

- Real J1850 PWM behaviour on a wire (no capture, no schematic).
- Whether `ATTP` stores or not on this firmware.
- Real `ATI`/`AT@1`/`STI`/`ATRV` output.
- VID/PID and Windows device names.
- Whether `ATBRD` is implemented.
- What FORScan leaves in the adapter's EEPROM.
- Counterfeit identification.
- The manuals.plus and device.report copies of the Vgate manual (403): protocol list is SECOND-HAND.
- The first post of the FORScan recall thread (not seen).
- The FTDI driver page and FTDI download page (not opened).
