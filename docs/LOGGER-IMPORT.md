# Importing a fast voltage logger recording

The OBD port is polled about once per second, so it cannot show a cranking dip. A separate logger (for example a
PicoScope on the battery posts, see the hardware guide) can. RangerDanger imports its CSV and lines it up with a stored
session so the dashboard can plot it next to `adapter_voltage` and `module_voltage`.

This adds **no diagnostic rule and no threshold**. Nothing in detection, summaries or investigations reads this data.
Nothing here has been checked against a real PicoScope file or a real truck: the accepted shapes come from
[research/PICOSCOPE-CSV-FORMATS.md](research/PICOSCOPE-CSV-FORMATS.md), which could not open a real export.

## Record and export
1. Probe the battery posts, not the OBD port. Record one channel. Keep the logger and the truck on the same session.
2. Save as CSV (comma, tab or semicolon delimited). One time column, one voltage column (a file with more columns needs
   `--channel`). Keep the units row ("(ms)", "(mV)") that PicoScope writes.
3. Let the RangerDanger session finish first. Importing into a session that is still recording is refused.

## Import
```powershell
uv run rangerdanger logger import crank.csv --session S-000012 --offset 41.5 --device "PicoScope 2204A" --dry-run
uv run rangerdanger logger import crank.csv --session S-000012 --offset 41.5 --device "PicoScope 2204A"
uv run rangerdanger logger list --session S-000012
uv run rangerdanger logger realign IMP-000001 --offset 42.3
uv run rangerdanger logger remove IMP-000001
```
Extra flags: `--channel NAME`, `--time-unit s|ms|us|ns`, `--voltage-unit v|mv|uv` for files that do not say. Exit codes:
0 done, 2 refused (nothing was written), 3 this exact file is already imported.

## What is accepted
- UTF-8 (BOM allowed); a Windows ANSI file is read with a warning. UTF-16, binary and NUL bytes are refused.
- Header row of names, then an optional units row, then blank lines, then numeric rows. The first data line must be a
  number: a bad first sample is refused, never skipped. Blank lines at the end are ignored, blank lines inside are not.
  Header lines over 1000 characters are refused. Time unit s, ms, us or ns, voltage V, mV or uV,
  from the file or from the flags. Decimal comma only with a semicolon or tab delimiter.
- Refused, with the line number: empty cells, NaN, Infinity (an overrange sample: record again on a larger range),
  text, a wrong column count, blank lines in the data, time that does not strictly increase, fewer than 2 samples,
  voltage outside -60..60 V (a plausibility check on the instrument, not a diagnostic limit).
- Limits: 64 MiB and 2,000,000 rows. A file of exactly 1,000,000 or 1,048,576 rows gets a warning: that is a known
  export cap, so the end may be cut off.
- The same file (same bytes, any name) cannot be imported twice, in any session. Remove the first import to redo it.

## How it is stored
Samples are never resampled, decimated or rounded (`logger_samples`). The only arithmetic is one division per value to
reach seconds and volts (for example `float("12345.6") / 1000` for mV), so values are as exact as a double allows.
The file is read once; the hash and the stored rows come from the same bytes. The import records
the file name (no folder), SHA-256, device (what you typed, default `unknown`), channel, the unit token as written in the file, sample count,
median interval and rate, how irregular the interval is, the offset, and whether you set it. Device, channel and file name lose control and bidirectional characters and are cut to 100 characters. `synthetic` always equals
the session's flag. Session time = logger time + offset, applied when read, so `realign` never touches the samples.
Imports live in the same database, so backup and deleting a session or vehicle data include them.

## Alignment (manual, honest limits)
The logger and the adapter have independent clocks that also drift. RangerDanger does not align them. Give `--offset`:
the number of seconds into the session at which logger time 0 falls. Use a shared event you can see in both traces
(for example key-on or the start of the dip in `adapter_voltage`). Without `--offset` the import is marked
**NOT ALIGNED** everywhere. Over a long recording small clock drift is possible; check both ends of the trace.

## Where it shows up
`GET /api/sessions/{id}/imports` (provenance, no samples), and `logger_voltage` in `/telemetry` (reduced to your
`points`, keeping the minimum and maximum of each bucket so a short dip survives). The JSON export carries import
metadata, not the raw logger rows. There is no way to import through the API, MCP or the AI assistant: the CLI is the
only door.

Synthetic test files come from `rangerdanger.simulator.logger_trace`. `seed-history` attaches one such trace, labelled
synthetic, to the demo low-battery session.
