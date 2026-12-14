# First connection: Vgate vLinker FS USB and the 2004 Ranger

**Status: written before the adapter arrived. Nothing here has been run against the real adapter or the real truck.**
Expected outputs below come from the software's own messages and tests (simulation), not from captured hardware.
If reality differs, believe reality, stop, and write down what you saw.

RangerDanger only reads. It cannot clear codes, run tests on parts, or change anything in the truck. The one thing it
cannot protect you from is the physical setting: do every step below **parked**, **outdoors** (or with the garage door
fully open), and never use the laptop while driving.

Related: [HARDWARE-BUYING-GUIDE.md](HARDWARE-BUYING-GUIDE.md), [research/VGATE-VLINKER-FS-USB.md](research/VGATE-VLINKER-FS-USB.md),
[ADAPTER-QUIRKS.md](ADAPTER-QUIRKS.md), [LOGGER-IMPORT.md](LOGGER-IMPORT.md), [FUEL-TRACKING.md](FUEL-TRACKING.md).

## The gating check (keep the return window open)

The research found that the vLinker FS USB probably speaks J1850 PWM, which this truck uses, but that was **not confirmed
on a real bus**. Until step 6 below shows **J1850 PWM** and the truck answers at least one engine reading, treat the
adapter as unproven for this truck. Do not discard the packaging and do not let the return window lapse.

## A. Before the adapter arrives (do these now)

1. Install and test:

   ```powershell
   cd <the folder where you cloned RangerDanger>
   scripts\setup.ps1
   scripts\test.ps1 -EndToEnd
   scripts\doctor.ps1
   ```

   Expected: `doctor.ps1` ends with `No blocking problems.` and, with no adapter plugged in, `INFO  Adapter: none found; that is fine for the demo`.
2. Look at the simulated flow so nothing is a surprise: `scripts\start-demo.ps1`, open **Set up > Connection wizard**
   (`#/connect`). Every step says "simulated: this proves the software path, not your truck". `scripts\stop.ps1` when done.
3. Keep your private truck facts local. Copy `vehicle-profiles\ford\ranger-2004.local.example.yaml` to
   `data\vehicle-local\ranger.yaml` and replace the `EXAMPLE-ONLY` values (battery model, what is known and unknown).
   That folder is ignored by git. **Do not put the VIN, plate, or a battery serial number in it**: the loader refuses
   anything shaped like a VIN. See [research/VEHICLE-COMPATIBILITY.md](research/VEHICLE-COMPATIBILITY.md) section 8.
4. Check recalls for your truck **by VIN on Ford's or NHTSA's own website**, in your browser. RangerDanger does not
   store your VIN and cannot tell you whether a recall applies. The air bag inflator campaigns listed in
   [research/RANGER-RECALLS-TSBS-FUELECONOMY.md](research/RANGER-RECALLS-TSBS-FUELECONOMY.md) are the first to check.
5. Optional but useful: photograph the transmission and axle ID tags and the battery label for your own records (keep
   the photos out of the repository). The research could not confirm what axle code R7 means from a Ford source.
6. Start logging fill-ups now (**Recordings > Fuel log**, `#/fuel`) so the fuel analysis has history when the truck is
   examined. Note the odometer at every fill, tick "full tank" only when you filled to the click, and tick "I missed
   logging earlier fills" if you skipped some.

## B. When the adapter arrives: at the desk, truck not involved

1. Inspect the package and the connector for damage. Software cannot prove an adapter is genuine; a banner match is
   evidence, not proof.
2. Plug it into the laptop's USB port **without** connecting it to the truck.
3. Open Device Manager (right-click Start, Device Manager) and look under **Ports (COM & LPT)**. Expected: an entry like
   `USB Serial Port (COM5)`. The number varies.
   - If it is under **Other devices** with a yellow warning, Windows has no driver. The adapter uses an FTDI serial
     chip (vendor code `0403`, from Vgate's documentation). Let Windows Update try first. If that fails, use the
     driver from FTDI's own site or the one Vgate supplies. **RangerDanger never installs drivers for you.** I could not
     verify the exact product ID, so do not rely on it to identify the adapter.
4. Close FORScan, OBDwiz, phone-link tools and anything else that could hold the port. Only one program can use a COM
   port at a time.
5. Run `scripts\doctor.ps1`. Expected lines (format from the script; your numbers will differ):

   ```
   INFO  Serial port: COM5, USB Serial Port (COM5), USB VID 0403 PID xxxx (could be an OBD adapter)
   INFO  FTDI port: USB VID 0403 is FTDI ... It is a hint, not proof of what the adapter is.
   INFO  Port sharing: FORScan or other programs may hold the port. Close them fully before starting a session.
   ```

   If several ports are listed, unplug the adapter, run it again, and use the port that disappeared.
6. **Do not flash firmware.** The research says PWM receive handling was fixed in firmware 2.2.78 and that 2.3.04 is
   current, but RangerDanger cannot read the adapter's firmware number with its read-only command set. If you want to
   check or update the firmware, use Vgate's own updater from Vgate's download page, separately from this software,
   and only with the adapter on the desk. That decision is yours; this guide does not require it.

## C. At the truck: key on, engine off (first session)

Checklist before you plug in:

- Truck parked on level ground, in Park, parking brake on, wheels chocked if on a slope.
- Outdoors or garage door fully open. Engine OFF. Key out.
- Laptop on a stable surface, cable clear of the pedals and the steering column. Nobody drives while it is connected.

1. Find the OBD-II port under the dashboard, between the steering column and the radio area. Push the adapter in fully.
2. Turn the key to **On** (dashboard lights on) but **do not start the engine**.
3. Start the read-only session:

   ```powershell
   scripts\start-live.ps1 -Port COM5
   ```

   (use your port). It prints the safety text and waits for you to type `PARKED`. Type it only if all the checks above
   are true. The dashboard opens.
4. Open **Set up > Connection wizard** (`#/connect`). Keep it open and read each step.

### What the wizard should show, and what to do

| Step | Good result | If it is blocked |
|---|---|---|
| Driver and port | A COM port found | Go back to section B. A port held by another program shows a plain message: close that program, unplug and replug, start again. |
| Identify adapter | Profile "Vgate vLinker FS USB" with identity "Banner match"; firmware may read "not readable with the read-only command set" | "Unknown" identity is allowed to continue but is noted. Do not trust it as a vLinker until you have compared its banner with Vgate's documentation. |
| Parked confirmation | Done (you typed PARKED) | The wizard cannot do this for you. |
| Active protocol | **J1850 PWM (protocol 1)** | Any other protocol, or "automatic", stops the session as `adapter_unsafe`. **Do not keep using it. Keep the return window open and contact the seller.** |
| Supported readings | A list of readings the truck answers | An empty list with the key on usually means the key is not fully On or the connector is not seated. |
| Trouble codes, freeze frame, readiness | Shown, or "none stored" | "No answer" is different from "no codes". Unknown is never shown as fine. |
| Other modules | Only the engine computer is reachable in this release; others say so | This is expected, not an error. |
| Telemetry coverage | Each reading is valid, stale, no data or unavailable | Stale means the data stopped arriving. Check the cable and the key position. |

State shown at the top: **Key on, engine off** is expected here. If it says **Unknown**, the engine speed reading is not
being answered yet.

5. Let it record for about 5 to 10 minutes with the engine off. Then **Stop** from the Hardware manager (`#/hardware`) or
   run `scripts\stop.ps1`.
6. Compare the adapter voltage shown on the Connection status panel with a multimeter at the battery posts. They will
   differ a little, because the OBD port is not the battery terminal, and RangerDanger labels it that way. This
   comparison is a calibration note, not a battery test.

## D. Engine running (only after section C went well)

1. Same safety checklist, outdoors, in Park with the parking brake on.
2. Start the session again (`scripts\start-live.ps1 -Port COM5`), start the engine, let it idle. The wizard state should
   change to **Engine running** (engine speed above 400 rpm; it is never guessed from voltage).
3. Let it idle for 10 to 15 minutes while warm, then stop the engine.
4. Record **three or more healthy sessions** on different days before trusting any "baseline" comparison. Rules marked
   as judgement have never been checked on this truck.

## E. Safe disconnect

1. Turn the key **Off**. The session should end by itself within a few minutes (the software gives up after a bounded number of silent replies and reconnect attempts; worst case about 4.5 minutes in simulation) and the wizard shows the end reason.
2. Run `scripts\stop.ps1` (it stops the server cleanly). Wait for it to finish.
3. Only then unplug the adapter from the OBD port.
4. Expected: a stored session you can open under **Recordings**. If the program crashed, the next start marks the
   session as interrupted and says so.

## F. Troubleshooting

| What you see | Meaning | What to do |
|---|---|---|
| "Access is denied" / `port_busy` | Another program holds the COM port | Close FORScan and any serial tools. Check Task Manager. Replug. |
| No COM port at all | No driver, bad cable, or the adapter is not seated | Section B step 3. Try another USB port (avoid hubs first, though the research notes some computers needed one). |
| `adapter_unsafe` / SEARCHING | The adapter started searching protocols, which this software refuses | Stop. Record exactly what the wizard says. This is a safety stop, not a crash. |
| Protocol is not J1850 PWM | The adapter or the truck is not using the expected network | Stop. Keep the return window open. Do not try other protocols. |
| "No echo from the adapter" | The adapter is not echoing what the software types, so nothing is sent (this protects the truck). Another tool such as FORScan may have switched echo off | Unplug the adapter for 10 seconds, plug it back in, close other programs, and start again. |
| Unable to connect / no data | Key not On, connector not seated, or the adapter cannot reach this truck | Check the key and seating once. If still nothing, stop and report. |
| Values marked STALE | The data stopped arriving | Check the cable. The end reason explains why. |
| A battery voltage that looks low | The OBD port voltage is not the battery terminal | Do a manual battery check (see the electrical playbook). The adapter reading cannot diagnose corrosion or battery health. |

## G. What to bring back for the next engineering session

Bring, in plain text and **without** the VIN, plate or serial numbers:

- the wizard step list and any BLOCKED text,
- the protocol line, the adapter banner text and firmware line,
- the list of readings the truck answered and the real request rate,
- any event names such as `adapter_quirk` that appeared,
- optional: the first 3 header lines and 5 data rows of one short PicoScope CSV, if you record battery voltage
  during cranking (see [LOGGER-IMPORT.md](LOGGER-IMPORT.md)).

## H. What is deliberately not here

Clearing codes, running component tests, reading ABS, air bag, 4WD or cluster modules, Ford-specific requests, firmware
flashing, and driver installs are not part of this release. If a step in a forum post asks for one of them, do not use
RangerDanger for it.
