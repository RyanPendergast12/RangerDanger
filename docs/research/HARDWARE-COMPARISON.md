# Hardware comparison

Accessed 2026-12-11 unless stated. Prices are USD before tax and shipping. Nothing here has been tested on the truck.

**Labels.** *Page*: we read it on the linked page. *Search*: seen only in a search result; check before buying. *Not verified*: we have no reliable figure. Confidence covers the whole row.

**Assumption.** The truck's protocol is expected to be SAE J1850 PWM (OBD pins 2 and 10, 41.6 kbit/s). Another document confirms that. If it is wrong, every adapter marked "Yes" below also covers the other legislated OBD-II protocols.

## Adapters

| Adapter | J1850 PWM | Ford MS-CAN | Link to PC | Commands | Draw at 12 V | Price / stock | Confidence |
|---|---|---|---|---|---|---|---|
| **[OBDLink EX](https://www.obdlink.com/products/obdlink-ex/)** | Yes | Yes | USB, FTDI | ELM327 AT + STN ST | 6.5 mA | $69.95, in stock (page) | High, see [known fault](#known-fault-in-some-obdlink-ex-units) |
| [OBDLink MX+](https://www.obdlink.com/products/obdlink-mxp/) | Yes | Yes | Bluetooth 3.0 | AT + ST | 62 mA awake, 2 mA asleep | $139.95, in stock (page) | High |
| [OBDLink SX](https://www.obdlink.com/products/obdlink-sx/) | Yes | No | USB, FTDI | AT + ST | 8 mA | $49.95, **out of stock**; reference manual calls it obsolete | High |
| [OBDLink LX](https://www.obdlink.com/products/obdlink-lx/) | Yes (STN11xx, FORScan table) | No | Bluetooth | AT + ST | Not checked | $89.95 (page) | Medium |
| [OBDLink CX](https://www.obdlink.com/products/obdlink-cx/) | **No** (CAN and ISO/KWP only) | No | Bluetooth LE | AT + ST | Not checked | $79.95 (page) | High: do not buy for this truck |
| [Vgate vLinker FS USB](https://www.vgatemall.com/products-detail/i-19/) | Claimed (search); Vgate tells owners of 2005-and-older cars to update firmware | Yes | USB, FTDI | AT + ST | Not found | $39.99, 100 units shown (page) | Medium; **FORScan withdrew its recommendation** |
| [Vgate vLinker MC+](https://www.vgatemall.com/products-detail/i-5/) | "All OBD-II protocols" (page); PWM named in manual (search) | Yes | Bluetooth | AT + ST | 24 mA awake, 3 mA asleep (search) | $66.99 (search), 100 units shown | Medium |
| [Vgate vLinker MS](https://www.vgatemall.com/products-detail/i-79/) | Not stated explicitly | Yes | Bluetooth | AT + ST | Not found | $74.99; page title still says "Coming soon" | Low |
| Generic "ELM327" clone | **Often missing** (pins 2/10 not wired) | No | Varies | Partial AT | Unknown | Not priced | High that it is a gamble |
| [Opus Mongoose-Plus Ford2](https://opusivs.com/j2534/mongoose/) (J2534) | Likely (Ford 1996-on software listed); bus list not found | Yes | USB or Bluetooth | J2534 DLL, not serial | Not found | $575.00 to $785.00 (page) | Medium |
| [VXDIAG VCX NANO Ford/Mazda](https://vxdiag.com/pages/vcx-nano-products-features) (J2534) | Claimed (search) | Yes | USB | J2534 DLL | Not found | Not verified: product page returned 429 | Low |
| [Tactrix Openport 2.0](https://www.tactrix.com/) (J2534) | Sources conflict | No evidence | USB | J2534 DLL | Not found | [Out of production](https://www.hpacademy.com/technical-articles/tactrix-openport-2-0-alternatives/) | Medium: avoid, clones are common |
| ESP32 + own transceiver | DIY only. An [Arduino PWM library](https://github.com/vittorioexp/J1850-Arduino-Transceiver-Library) exists (search); ESP32 use unproven | No | USB/Wi-Fi | You write it | Depends on design | Board [$19.95](https://www.adafruit.com/product/5364) | Low: wrong job for an ESP32 |
| Raspberry Pi | Not by itself. Plug an OBDLink EX into it | Through the EX | Linux serial | Same as adapter | Needs switched power | See below | High |

Over-voltage: OBDLink states up to 100 V for EX, MX+ and SX. Operating range is 8 to 30 V for the EX and 8 to 18 V for the MX+ and SX. The EX spec table lists no separate sleep current.

### Why CAN features do not decide this
MS-CAN and HS-CAN matter on newer Fords. On a J1850 PWM truck they are probably unused. The EX has them anyway, and it is the cheapest in-stock OBDLink that supports PWM.

### FORScan's position
- [FORScan home page](https://forscan.org/): the EX was developed with FORScan. The vLinker FS USB was removed from the recommended list on 2025-02-05 for unresolved problems, although the [download page](https://forscan.org/download.html) still links to it.
- [FORScan adapter article](https://forum.forscan.org/viewtopic.php?t=6142): EX adapter latency 0 to 2 ms, MX+ 6 to 20 ms. It says USB is much more reliable than wireless on Windows. (Article last updated 2019.)

### Known fault in some OBDLink EX units
[Manufacturer notice](https://www.obdlink.com/support/ex/obdlink-ex-can-error-7-2-1/), updated 2026-11-24. Affected units have **all** of these: hardware revision 2.7.1, made after June 2026, serial above 223230440700, and a PC USB port above 5.10 V. The maker estimates under 0.5% of users. Production is paused, a firmware workaround is in closed beta, and buyers are told to contact support first if unsure.

FORScan describes it as a [CAN transceiver fault](https://forum.forscan.org/viewtopic.php?t=31097). **Our inference, not a manufacturer statement:** a J1850 PWM truck may not be affected, because it does not use that transceiver.

## Serial driver facts (OBDLink EX)

| Fact | Value | Source |
|---|---|---|
| Default port settings | 115200 baud, 8N1 | [OBDLink reference manual, rev F](https://www.scantool.net/scantool/downloads/98/stn1100-frpm.pdf) |
| Recommended maximum | 2,000,000 baud | Same |
| Change speed | `STBR <baud>` (software), `STSBR <baud>` (by hand). Resets on power cycle unless `STWBR` saves it | Same |
| Identify | Banner `ELM327 v1.4b`; `STI` firmware; `STDI` hardware, e.g. `OBDLink EX r1.0.0` | Same |
| Select J1850 PWM | `ATTP1` tries ELM327 protocol 1 without storing it. `ATSP1` may save it as the adapter's default. `STP 11` is the ST equivalent | [ELM327 datasheet](https://www.elmelectronics.com/wp-content/uploads/2020/05/ELM327DSL.pdf), reference manual |
| Chip | STN2230, STN2231 or STN2232 by revision | Reference manual |
| USB ID | VID 0403, PID 6015 | [Third-party test of a real EX](https://github.com/nicremo/open-obd-gui/pull/4); not published by OBDLink. This is the generic FTDI FT-X ID, so confirm with `STDI` |
| No truck power | The EX still answers from USB power when pin 16 is dead and may report `CAN ERROR`. Check `ATRV` | Same test |
| Latest firmware seen | 5.13.1 (2026-07-08) | [Quoted in forum](https://forum.forscan.org/viewtopic.php?t=31097); [update page](https://www.scantool.net/downloads/updates/obdlink_ex/) |

Bluetooth OBDLinks have a fixed baud rate. Genuine ELM327 chips default to 38400 (or 9600). Do not use `STWBR`, `ATPP` writes or sleep settings from a read-only app: they change the adapter's stored settings.

**Sampling rate.** FORScan gives 20 to 40 ms minimum bus response for Ford J1850 PWM. Adding 0 to 2 ms for the EX gives a *calculated* ceiling of about 24 to 50 single requests per second, shared across all signals. Older general references quote 150 ms per PID (search). Ten signals may therefore refresh between about 0.7 and 5 times a second. Measure it on the truck.

## Voltage, sensors and edge collector

| Item | Why | Price / stock | Confidence |
|---|---|---|---|
| [PicoScope 2204A](https://www.saelig.com/product/picoscope-2204a.htm) | Best ready-made way to see a cranking dip. ±20 V range reads a 12 V battery directly; up to 1 MS/s streaming; ±100 V input protection; 8-bit, ±3% ([datasheet](https://www.picotech.com/download/datasheets/picoscope-2000-series-data-sheet-en.pdf)) | $189.00, in stock, but allows 3-4 weeks extra lead time (page). [TEquipment](https://www.tequipment.net/Pico/2204A/PC-Based-Oscilloscopes/) $189.00 (search; page loads) | High |
| [DATAQ DI-1100](https://www.dataq.com/products/di-1100/) | Cheaper, published protocol and Python examples, 20 kS/s or more. **±10 V only, so it needs a resistor divider** | $79 (page) | High |
| LabJack U3-HV | -10/+20 V inputs, Python | $160 (old search result); page returned 429 | Low |
| [Adafruit INA228](https://www.adafruit.com/product/5832) | 0 to 85 V sensing, 20-bit, 50 us to 4.12 ms conversions ([TI](https://www.ti.com/lit/ds/symlink/ina228.pdf)) | $14.95, in stock (page) | High |
| [TI INA226](https://www.ti.com/product/INA226) | Older 16-bit, 36 V part; less headroom | Bare chip from about $2 | Medium |
| Fuse and TVS diode | Fuse at the battery end. SMBJ24A: 24 V standoff, 38.9 V clamp (search). We did not confirm an automotive-qualified part or load-dump rating | Fuse holder [$3.39](https://powerwerx.com/atc-ato-inline-fuse-holder-12-gauge-black) (page) | Medium |
| [USB GPS, 10 Hz](https://www.adafruit.com/product/4279) | Road speed and position | $29.95, 26 in stock (page) | High |
| [LIS3DH accelerometer](https://www.adafruit.com/product/2809) | Vibration, braking | $4.95, in stock (page) | High |
| [Mini USB microphone](https://www.adafruit.com/product/3367) | Engine sound experiments; not calibrated | $5.95, in stock (page) | High |
| [Raspberry Pi 4, 2 GB](https://www.pishop.us/product/raspberry-pi-4-model-b-2gb/) | Edge collector | $67.50, in stock (page) | High |
| [Raspberry Pi 5, 4 GB](https://www.sparkfun.com/raspberry-pi-5-4gb.html) | More power than needed | $110.00, in stock (page) | High |
| [Pololu D36V50F5](https://www.pololu.com/product/4091) | 12 V to 5 V, accepts up to 50 V, reverse protected to 40 V | $44.95 (page); stock not verified | Medium |
| [CarPiHAT](https://www.tindie.com/products/tjd/carpihat-raspberry-pi-car-interface-pcb/) | Car power plus safe shutdown for a Pi | $90.00, **out of stock** (page) | High |

General voltage loggers at 1 to 16 samples per second are too slow for cranking.

## Bench simulators

| Simulator | J1850 PWM | Price / stock | Confidence |
|---|---|---|---|
| **[Freematics OBD-II Emulator MK2](https://freematics.com/store/index.php?route=product/product&product_id=71)** | Optional, +$80 | $395 + $80 = **$475**, in stock (page) | High |
| [ScanTool J1850 PWM simulator](https://www.scantool.net/j1850-pwm-ecu-simulator/) | Yes | Discontinued | High |
| ScanTool ECUsim 2000 / 5100 | Optional | Not verified: live product URLs returned 404; only a vendor test site showed prices | Low |

## Link check, 2026-12-11

Automated requests with a desktop browser user agent, following redirects.

- **200:** every linked page above except those listed next.
- **403, blocks automated checks:** FTDI driver site, raspberrypi.com, Newegg, DigiKey, Newark, Back Market, forscan.org/forum (forum.forscan.org loads).
- **429, rate limited:** vxdiag.com product page, labjack.com, thepihut.com, stmtuned.com.
- **202, content not confirmed:** talkford.com. **403:** eBay search page.
- **Amazon:** the one page tried returned 200 but no readable content, so no Amazon price is used.
