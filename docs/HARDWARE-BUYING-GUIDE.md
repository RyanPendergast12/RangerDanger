# Hardware buying guide

> **Update 2026-12-14.** The owner bought a **Vgate vLinker FS USB**, not the OBDLink EX recommended below. Its J1850 PWM support is probable (firmware changelog) but unconfirmed on a real bus: see [research/VGATE-VLINKER-FS-USB.md](research/VGATE-VLINKER-FS-USB.md) and [FIRST-CONNECTION.md](FIRST-CONNECTION.md). The OBDLink advice below stays as the researched alternative if the vLinker fails the protocol check.

## Buy this

**OBDLink EX (USB), $69.95, from [obdlink.com](https://www.obdlink.com/products/obdlink-ex/).** In stock with free US shipping when checked on 2026-12-11.

One adapter and one Windows 11 laptop are enough to start.

> **Not tested yet.** No hardware in this guide has been tested on the truck. The advice comes from manufacturer pages and forum reports.

**Read this before ordering.** The maker has confirmed a [fault in some recent EX units](https://www.obdlink.com/support/ex/obdlink-ex-can-error-7-2-1/) (revision 2.7.1, made after June 2026). It estimates that fewer than 0.5% of users are affected. The fault has been described as a CAN problem. This truck is expected to use an older system, J1850 PWM, so it may not matter here, but that is our reasoning and not the maker's promise.

- Email OBDLink support first, and ask whether current stock is suitable for a 2004 Ranger using J1850 PWM.
- Buy direct. OBDLink advertises a 180-day money-back guarantee and a 3-year warranty.
- If you would rather avoid the question, buy the [OBDLink MX+](https://www.obdlink.com/products/obdlink-mxp/) for $139.95. It uses Bluetooth, which is slower and less dependable on Windows.

## Three complete setups

Prices were checked on 2026-12-11 and exclude tax. Shipping is extra except where noted. "Allowance" means our estimate, not a quoted price.

**Do you need a laptop?** Yes, for use in the truck. If your Windows 11 PC is a laptop, you are set. If it is a desktop, add a used Windows 11 laptop. Search results showed refurbished Dell Latitudes from about $204 to $245, but we could not open those listings to verify them.

### 1. Budget: $69.95

| Item | Cost |
|---|---|
| [OBDLink EX](https://www.obdlink.com/products/obdlink-ex/), free US shipping | $69.95 |
| USB connection to the PC (the EX is a wired USB adapter; its page does not give the cable length) | $0 |
| Windows 11 laptop you already own | $0 |
| Enclosure and power supply: not needed | $0 |
| **Total** | **$69.95** |

This reads codes and live data. It cannot show cranking dips.

The [vLinker FS USB](https://www.vgatemall.com/products-detail/i-19/) costs $39.99, but FORScan stopped recommending it in February 2025, and it may need a firmware update for a truck this old. Saving $30 is not worth it.

### 2. Recommended for development: about $265

| Item | Cost |
|---|---|
| [OBDLink EX](https://www.obdlink.com/products/obdlink-ex/) | $69.95 |
| [PicoScope 2204A](https://www.saelig.com/product/picoscope-2204a.htm) with probes, for cranking voltage. The seller warns of 3-4 weeks extra lead time | $189.00 |
| [Inline fuse holder](https://powerwerx.com/atc-ato-inline-fuse-holder-12-gauge-black) for the battery test lead | $3.39 |
| 1 A blade fuses | $3 allowance |
| Enclosure and power supply: not needed, both tools run from the laptop | $0 |
| Windows 11 laptop you already own | $0 |
| **Total** | **$265.34** |

Optional, for software work without the truck: [Freematics OBD-II Emulator MK2](https://freematics.com/store/index.php?route=product/product&product_id=71) with the J1850 PWM option, $395 + $80 = **$475**. Without that option it will not act like this truck.

### 3. Advanced permanent monitoring: about $293

This is a project, not a finished product. **RangerDanger is a Windows app, and nothing for the Raspberry Pi has been tested.** Do this only after setup 1 or 2 works.

| Item | Cost |
|---|---|
| [OBDLink EX](https://www.obdlink.com/products/obdlink-ex/) | $69.95 |
| [Raspberry Pi 4, 2 GB](https://www.pishop.us/product/raspberry-pi-4-model-b-2gb/) | $67.50 |
| [32 GB microSD card](https://www.pishop.us/product/microsd-card-32-gb-class-10-blank/) | $13.95 |
| [Raspberry Pi 4 case](https://www.pishop.us/product/raspberry-pi-4-case-red-white/) (enclosure) | $5.95 |
| [Pololu D36V50F5](https://www.pololu.com/product/4091), 12 V to 5 V supply (stock not verified) | $44.95 |
| [INA228 voltage sensor](https://www.adafruit.com/product/5832) | $14.95 |
| [USB GPS](https://www.adafruit.com/product/4279) | $29.95 |
| [LIS3DH accelerometer](https://www.adafruit.com/product/2809) | $4.95 |
| [USB microphone](https://www.adafruit.com/product/3367) | $5.95 |
| Three [inline fuse holders](https://powerwerx.com/atc-ato-inline-fuse-holder-12-gauge-black) at $3.39 | $10.17 |
| Fuses, surge diodes, USB-C power lead, sensor cables, wire, small box for the loose boards | $25 allowance |
| Your Windows 11 PC, for viewing data | $0 |
| **Total** | **$293.27** |

Two problems to solve first:

- **Shutdown.** Cutting power with the key can corrupt the memory card. The [CarPiHAT](https://www.tindie.com/products/tjd/carpihat-raspberry-pi-car-interface-pcb/) handles this but was out of stock at $90.00. Until you have something similar, use a read-only system card.
- **Power feed.** Accessory circuits often switch off during cranking, so the Pi could lose power at the moment you want to record. Have someone who knows vehicle wiring choose the feed. Do not leave a Pi on an always-live circuit.

## Why the EX fits this Ranger

- It supports J1850 PWM, the system this truck is expected to use. Many cheap "ELM327" adapters claim to but leave out the wiring.
- It uses USB, with much less delay than Bluetooth.
- It has a [published command manual](https://www.scantool.net/scantool/downloads/98/stn1100-frpm.pdf), which an open-source project needs.
- It was designed with FORScan, the well-known Ford diagnostic program, so you can cross-check results.
- The newer Ford networks it also supports (HS-CAN and MS-CAN) are probably irrelevant here.

You do not need a dealer-style J2534 interface. Those cost $575 and up and are mainly for reprogramming, which RangerDanger never does.

## Cables and driver

The EX plugs into the truck at one end and the laptop's USB port at the other. If your laptop has only USB-C ports, check the plug type with OBDLink before ordering. Plug it straight into the laptop if you can. If you must use a USB-C adapter or hub, note the model in case you need support.

Windows normally installs the driver by itself when the PC is online. The adapter's yellow light means the driver is installed. If the red light stays on, get the "FTDI Virtual COM Port Driver" from [OBDLink's EX support page](https://www.obdlink.com/support/ex/).

## USB or Bluetooth?

Choose USB. FORScan's developers say wireless adapters are much less reliable on Windows. Bluetooth avoids a cable across the footwell, but adds pairing, extra ports and dropouts. If you use an MX+, pair it in Windows first, then use the **outgoing** COM port.

## Find the COM port

1. Plug the adapter into the PC.
2. Right-click **Start** and choose **Device Manager**.
3. Open **Ports (COM & LPT)**.
4. Look for **USB Serial Port (COM*x*)**, for example COM5.
5. Not sure which one? Unplug the adapter and see which entry disappears.

## Firmware

Leave it alone if the adapter works. If you have trouble, use only [OBDLink's update page](https://www.scantool.net/downloads/updates/obdlink_ex/). Update with a reliable USB connection, and never while taking a reading. The newest version we saw mentioned was 5.13.1 (July 2026). RangerDanger does not update firmware.

## Find the OBD-II port

Look under the dashboard on the driver's side, near the steering column and above the pedals. It is a 16-pin socket, wider on one side. We found this in [third-party guides](https://www.klavkarr.com/location-plug-connector-obd/Ford-ranger-1), not a Ford manual.

## Connect and disconnect safely

**Connect**

1. Park on level ground, set the parking brake, and select Park (or Neutral with a manual).
2. Work outdoors or with the garage door fully open. Exhaust gas can kill.
3. Turn the key off.
4. Check that the port is clean and no pins are bent.
5. Push the adapter in straight. The plug fits one way only, so do not force it.
6. Keep the cable clear of the pedals and steering.
7. Connect USB to the laptop.

**Disconnect**

1. Stop the app.
2. Turn the key off.
3. Unplug USB.
4. Hold the adapter body, not the cable, and pull straight out.

Never operate the laptop while driving. Have a passenger do it, or record and look later.

## First connection

Stay parked and ventilated the whole time.

1. Connect as above with the key off.
2. Turn the key to **On** without starting the engine.
3. In the RangerDanger folder, open PowerShell and check the setup:

   ```powershell
   scripts\doctor.ps1
   ```

4. Start live data, using your own port number:

   ```powershell
   scripts\start-live.ps1 -Port COM5
   ```

5. Check that the readings make sense. Engine speed should be 0, and battery voltage should be roughly 12 V.
6. Only then start the engine. Engine speed should rise and voltage should usually climb to about 14 V.
7. If anything behaves oddly, stop the app, turn the key off and unplug the adapter.

Do not leave the key on with the engine off for long. It drains the battery.

## What the ignition does

| Key | What to expect |
|---|---|
| Off | The adapter may light up, because the port has constant battery power. The engine computer does not answer. This is normal. |
| On, engine off | The computer should answer. Codes and most readings work. |
| Cranking | The connection may drop for a moment. |
| Running | Full live data. |

## Battery drain

| Adapter | Draw | Over 30 days |
|---|---|---|
| OBDLink EX | 6.5 mA | about 4.7 Ah |
| OBDLink MX+, asleep | 2 mA | about 1.4 Ah |
| OBDLink MX+, awake | 62 mA | about 45 Ah |

The draw figures are the maker's; the 30-day numbers are our arithmetic. A truck battery holds very roughly 50 to 70 Ah, and the truck has its own drain as well. **Unplug the adapter when you finish.**

## Troubleshooting

| Problem | Try this |
|---|---|
| No COM port | Use another USB port, then install the driver above. |
| Port is "busy" | Close FORScan, OBDwiz and any other scan tool. Only one program can use the port. |
| Adapter answers, truck does not | Turn the key to On. Push the adapter fully in. |
| Voltage reads near 0 | The port has no power. Check the fuse it shares with the cigarette lighter, [listed as number 29](https://www.therangerstation.com/tech/2004-2011-ford-ranger-fuse-box-diagrams/). Sources disagree on 15 A or 20 A, so follow your owner's manual. |
| Wrong speed in other software | Set 115200 baud. |
| Repeated "CAN ERROR" | Check the key, the fuse and the plug. Then see the fault notice above and email OBDLink with "CAN ERROR" in the subject. Keep the adapter. |
| Drops out while cranking | Often normal. Reconnect once the engine runs. |
| Cheap clone will not connect | It probably lacks J1850 PWM. Replace it. |

## Why OBD cannot show a cranking dip

When the starter turns, battery voltage falls sharply and recovers within a second or two. The deepest part can last only milliseconds. OBD misses it for three reasons:

- It asks a question and waits for each answer. This truck can probably manage a few dozen answers a second at best, shared across every reading.
- The engine computer may stop answering while voltage is low.
- It reports voltage at the computer or the plug, not at the battery.

So a normal OBD voltage reading does **not** prove the battery is healthy.

**Buy the [PicoScope 2204A](https://www.saelig.com/product/picoscope-2204a.htm), $189.00.** It can take up to a million readings a second, and its 20-volt range suits a 12-volt battery.

1. Set the probe switch to x1 and the range to ±20 V.
2. With the engine off, put the fused lead on battery positive, with the fuse close to the battery. Clip ground to battery negative.
3. Keep leads away from the fan, belts and exhaust.
4. Run the laptop on its own battery, not a charger. The scope's ground is joined to the laptop's.
5. Record about 10 seconds at 1,000 or more readings per second, then start the truck.

Never connect this scope to ignition coils or injectors. Their voltage spikes can exceed its limits.

A cheaper choice for tinkerers is the [DATAQ DI-1100](https://www.dataq.com/products/di-1100/) at $79. It only accepts ±10 V, so it needs a resistor divider before it can touch a 12 V battery. RangerDanger does not read either device yet; use the maker's software.

## Optional upgrades

Buy these only when you have a use for them.

- **Bench testing:** Freematics emulator with J1850 PWM, $475.
- **Road speed and location:** [USB GPS](https://www.adafruit.com/product/4279), $29.95.
- **Vibration:** [LIS3DH accelerometer](https://www.adafruit.com/product/2809), $4.95. It needs a small computer such as a Pi.
- **Engine sound:** [USB microphone](https://www.adafruit.com/product/3367), $5.95.

Full comparison, sources and link checks: [research/HARDWARE-COMPARISON.md](research/HARDWARE-COMPARISON.md).
