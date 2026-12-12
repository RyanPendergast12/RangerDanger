# Known limitations

Consolidated from the research logs in [agents/](agents/), [PROTOCOL-ANALYSIS.md](PROTOCOL-ANALYSIS.md) and the code.

**Nothing has been tested on a real truck or with a real adapter.** All results come from documents and a simulator that this project wrote.

## What OBD cannot show on this truck

- The true cranking minimum. Voltage is sampled about once a second at best, and a dip can last milliseconds. A normal reading does **not** prove the battery is healthy.
- Voltage at the battery posts. The adapter measures at the OBD port, behind a fuse and wiring. Adapter error is typically about 2 % before calibration.
- A corroded terminal, as such. A voltage-drop test or a look at the terminal is needed.
- Fuel pressure, compression, oil pressure, exhaust back-pressure, coolant level, brakes or bearings.
- Misfire counts in live data. Between codes, a mild misfire is invisible.
- O2 sensor waveforms and short dropouts.
- A flashing check-engine lamp. Only on or off is reported, so ask the driver.
- Faults the engine computer hides by substituting a default value or pausing a test.

Signals are read one after another, so values shown together can be a second or more apart.

## Expected gaps on a 2004 Ranger

These are predictions from documents. The live support list always wins.

- No control-module voltage, run time, manifold pressure, fuel level or barometric pressure.
- No permanent codes: the phase-in began with model year 2010.
- VIN over OBD and pending codes may not answer.
- Only the engine computer answers. ABS, airbag, 4WD and junction box use ISO 9141, and the instrument cluster uses CAN; none is supported.
- Mode `$06` results are raw. Their scaling is not confirmed.

## Unknown until a truck is connected

- Response headers, reply time, sample rate, and whether a second module answers.
- Whether a 100 ms gap between requests is needed, or enough.
- How the engine computer and adapter behave while cranking and after key-off.
- Whether the OBDLink EX fault affects J1850 PWM. "Probably not" is our inference.
- **Whether every OBDLink EX supports J1850 PWM.** The maker's page says yes; one project issue in the protocol research says no. We rely on the maker.
- The delay that echo checking adds, above all over Bluetooth, and whether a real adapter echoes as expected.
- Exact text layout of a real adapter's replies.

## Detection

- Many thresholds are judgement, because no source gives a number for this truck. Each rule says which in `threshold_basis`.
- Ford calls its 2004 reference values typical and says they may vary by 20 %. They are not limits.
- The research suggests a lower coolant warning for the V6 engines (106 C) than for the 2.3L (111 C). The rules use 111 C for all engines, so a V6 is
  warned later than it could be.
- Baseline rules need at least three sessions without findings.
- Whether the 2.3L was sold with 4x4 is unresolved.
- The simulator is a plausibility model. It proves that rules fire on the patterns they describe, not that real faults look that way.
- Hypothesis scores are rankings, not probabilities.

## Platform

- Windows is the only system used in development. The scripts are Windows only.
- The local API and the database have no password. See [SECURITY.md](../../SECURITY.md).
- pyserial 3.5 dates from 2020 and does not list current Python versions. It is untested with hardware here.
- Deleting vehicle data leaves earlier backups in place.
- The unsafe-advice filter for AI answers can miss wordings.
- AI answers can be wrong even when they cite evidence.
