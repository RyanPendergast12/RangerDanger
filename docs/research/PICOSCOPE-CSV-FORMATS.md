# PicoScope CSV export formats (research for the external-logger importer)

Researched 2026-12-13. Purpose: build the importer for external battery-voltage
recordings (logger named in docs/HARDWARE-BUYING-GUIDE.md: PicoScope 2204A) from
evidence, not assumption.

Evidence labels used below:

- VERIFIED = I read the source text myself (fetched page/PDF) and quote it.
- SECOND-HAND = a search-result summary of a page I could NOT open (HTTP 403).
  Treat as a lead, not as proof.
- UNVERIFIED = inference or hearsay.

Bottom line: no real PicoScope-exported file and no verbatim example row could
be opened. Pico's own forum (picotech.com/support) returns HTTP 403 to the
fetch tool. The layout below is pieced together from Pico's manual (VERIFIED,
but it says little about headers) and third-party readers (VERIFIED code, but
they are code, not files). Section 4 lists the questions only a real file can
settle.

## 1. Summary table of format variants

| Variant | Evidence level | Header shape | Time unit | Delimiter | Decimal |
|---|---|---|---|---|---|
| PS6 / PS7 "CSV (Comma delimited)" | Partly VERIFIED (manual: comma; time first, then one value per active channel). Header shape from reader code only | 3 header lines before data: names row, units row, one more line (probably blank, UNVERIFIED which). Names likely "Time", "Channel A"... (SECOND-HAND) | Written in the units row: reader code handles "(s)", "(ms)", "(us)". Not fixed; chosen by software per capture (how is UNVERIFIED) | Comma per manual | Point presumed, UNVERIFIED |
| PS6 / PS7 "Text (Tab delimited)" .txt | VERIFIED (PS7 manual: "The columns are the same as those in the CSV format") | Same as CSV, presumably | Same | Tab | Same |
| Semicolon CSV | SECOND-HAND (ps_signal PyPI page, search summary: semicolon, units row "(ms);(mV)", "as exported from PicoScope 6.14.x"; I could not open the page body). A gist uses delimiter=';' with skiprows=37 which is a different (non-scope) file, ignore | Name row + units row | ms, mV in that example | Semicolon (locale dependent?) | Unknown |
| Locale-affected export (German/Italian Windows) | SECOND-HAND only (forum thread "Comma as decimal point", p=71041, 403). Described: comma used as both separator and decimal point; Pico staff suggested semicolon. About serial-decode export, so may not apply to waveform CSV | n/a | n/a | comma or semicolon (UNVERIFIED) | comma possible |
| Streaming / long capture | VERIFIED limits only (see section 3) | same | same | same | same |

I could not verify that the PS7 Save dialog exposes any delimiter or decimal
option. The PS7 manual section 8.3 lists none.

## 2. Findings per question

### 2.1 PicoScope 7 Save As CSV

- VERIFIED. PS7 User's Guide (dataTec copy, copyright 2025), section 8.3 Save
  dialog: "CSV (Comma delimited) files (.csv) Stores waveforms as a text file
  with comma-separated values. This format is suitable for importing into
  spreadsheets such as Microsoft Excel. The first value on each line is the
  time stamp, and it is followed by one value for each active channel,
  including currently displayed math channels."
- VERIFIED. Same section: "Text (Tab delimited) files (.txt) Stores waveforms
  as a text file with tab-separated values. The columns are the same as those
  in the CSV format."
- VERIFIED. Buffer handling, same section: "All saves all of the waveforms in
  the selected file format... If the selected file format does not support
  multiple waveforms, PicoScope creates a new directory containing multiple
  files." "Current only saves the single waveform that is currently on view."
  "Choose range Saves the specified list or range of waveforms ... Example
  format: 1, 2, 10-20." So multi-buffer CSV export = one file per buffer in a
  new directory (the manual says this for formats that lack multi-waveform
  support; it does not name CSV explicitly, so applying it to CSV is an
  inference).
- VERIFIED. Math channels: included as extra columns if displayed (quote
  above). Reference waveforms: not mentioned (UNVERIFIED).
- VERIFIED. Section 8.6 "Copy as text": More... > Copy as text copies "the raw
  waveform data in text format to the clipboard". Its delimiter/header format
  is not described. UNVERIFIED that it matches the CSV file.
- NOT FOUND in the manual: header lines, units row, column names, time unit
  rules, number precision, decimal separator, locale behaviour, BOM,
  encoding, Excel-friendly options. The PS7 guide says it "is still in
  development" (cover note in the dataTec copy).
- Time starts at negative trigger-relative value: UNVERIFIED. Not stated
  anywhere I could open. Pico graphs are trigger-relative, so it is plausible,
  but do not rely on it.

### 2.2 PicoScope 6 CSV export

- VERIFIED. PS6 Training Manual (DO226-3, 2014, batronix copy), file-format
  table: "csv  Stores up to 1 million samples", "txt  Stores up to 1 million
  samples", "MATLAB ... no limitation on the number of samples."
- VERIFIED. Same manual: option to save only the current buffer ("if there
  were 32 buffers and the current view is on buffer 12, saving will save
  buffer 12 out of 32") or a specified set of buffers.
- SECOND-HAND. PS6 user guide text quoted by search tool: "Stores waveforms as
  a text file with comma-separated values", same as PS7.
- Differences PS6 vs PS7: PS6 CSV capped at about 1 M samples (VERIFIED in
  2014 manual). A blog post (mjt.me.uk, VERIFIED, below) shows a truncated
  export of exactly 1,048,576 data rows, which suggests a cap at the Excel row
  limit. The post is undated in what I read and I do not know the PS version.
  Whether PS7 keeps a cap: UNVERIFIED.

### 2.3 Header lines and units row (the key point)

- VERIFIED (code). monashspa.common.picoscope (GPL, Monash University),
  https://monashspa.readthedocs.io/en/latest/_modules/monashspa/common/picoscope.html:
  `df = pandas.read_csv(filepath, skiprows=[1,2], usecols=[0,1,2], na_values=[...])`
  with the comment "skip the second line"; units read separately with
  `pandas.read_csv(filepath, nrows=2, ...)` then `time_unit = df[df.columns[0]].values[0]`
  and compared to the literal strings '(ms)', '(us)', '(s)' (parentheses
  included). Row 1 = names, row 2 = units. Row 3 is skipped too; nothing says
  what it holds.
- VERIFIED (code). A MATLAB gist (gist.github.com/AllanLRH/850f7aa6decd5eac329d)
  does `data = csvread(csvFilePath, 3); % Three header lines`. Agrees: 3 lines.
- VERIFIED. mjt.me.uk/posts/picoscope-csv-size-limits/: a truncated export had
  "1,048,579 lines: 3 header lines and 1,048,576 data rows" (my paraphrase of
  the fetch summary; the page text itself was summarised by the tool, not
  quoted). Third independent hint of 3 header lines.
- Third header line contents: UNVERIFIED. Candidates: blank line, or a second
  units/blank line. Importer must not assume; skip by content (see section 3).
- SECOND-HAND. Pico forum post p=41745 (403): a header showing "(s)" and "(V)"
  on the second row; the poster complained time values did not match the
  header unit and had to "manually append e-6 to each time entry". Suggests
  the time column can be in microseconds while another row/header says
  seconds, or the unit label does not match the numbers. This is a gotcha:
  header time unit might lie. UNVERIFIED either way.
- SECOND-HAND. Pico forum topic5048 (403): in some PS6 exports the column
  order was Time, Channel B, Channel A while the header still read
  "Channel A, Channel B". Thus: trust header names only with caution when
  more than one channel exists. For our single-channel use, require exactly
  one data channel.

### 2.4 Overrange and special values

- VERIFIED (code docstring, monashspa): "The picoscope software will save
  overrange values in the csv file as either "Infinity" or the unicode symbol
  for infinity". Code uses
  `na_values=['Infinity', '-Infinity', '∞', '-∞']`.
  So overrange samples are non-numeric text tokens, not empty cells.
  Empty cells for out-of-range: UNVERIFIED (not seen).
- Encoding of the infinity symbol (UTF-8 vs UTF-16 vs ANSI) and BOM: UNVERIFIED.
  The Monash reader passes no encoding argument, which means it reads
  pandas' default UTF-8; this hints but does not prove UTF-8 files.
- Micro sign: the reader looks for "(us)" with ASCII "u", not the micro sign.
  Whether PicoScope writes "us" or the micro sign: UNVERIFIED. The reader
  author only coded "us", which weakly suggests ASCII, but Monash may not
  have seen files from every version.
- Trailing delimiters: UNVERIFIED.

### 2.5 Delimiter and decimal / locale

- VERIFIED: manual says comma-delimited CSV and tab-delimited TXT.
- SECOND-HAND: forum thread p=71041 "Comma as decimal point": on German/Italian
  Windows, comma used for both separator and decimal (about serial-decode
  export); Pico staff said semicolon is a good choice, bug reported as fixed
  then regressed. Date unclear. So a locale-dependent CSV is possible in some
  versions. UNVERIFIED for waveform export.
- SECOND-HAND: ps_signal (PyPI) says it works with PS 6.14.x exports with
  semicolon delimiter and units row like "(ms);(mV)". Could not open page. If
  true, semicolon CSV exists in the wild (maybe from a semicolon-list-separator
  locale, UNVERIFIED).
- Conclusion: delimiter must be sniffed (comma, semicolon, tab). Decimal
  comma can only occur safely with semicolon or tab delimiter; with a comma
  delimiter it would be ambiguous.

### 2.6 Streaming / long recordings, sampling uniformity, 2204A

- VERIFIED. "Using PicoScope PC Oscilloscopes for Fast USB Data Acquisition"
  (Pico, March 2009, https://www.picotech.com/download/manuals/PicoScopeUSBStreaming.pdf):
  "PicoScope 6 limits the sampling rate to 1 MS/s in streaming mode ... If you
  request a faster sampling rate, then the program switches to block mode."
  Table: PicoScope 2000 2-channel: record length 2 MS, 1 MS/s. Note: 2009 PDF;
  current PS6/PS7 numbers may differ. The 2204A is not named in it.
- VERIFIED. Same PDF: "In streaming mode ... capture data continuously".
  Streaming data aggregation/decimation can occur ("data aggregation to
  compress the sampled data"), which keeps a uniform output rate in the
  API; a CSV from PicoScope after decimation is still presumably uniform
  (UNVERIFIED).
- Uniform spacing in the exported CSV: UNVERIFIED for CSV files. The AWG
  CSV (PS7 section 11.3.3) is explicitly "evenly spaced in time", but that is
  a different file (single column, no time). The mjt.me.uk script rebuilds a
  time axis from `Tstart`, `Length`, `Tinterval` (.mat export), which shows the
  scope's native data is a fixed interval record. Strongly suggests the CSV
  time column is generated as start + n*interval, so derive sample rate from
  median delta-t and cross-check with the claimed rate, but this is inference.
- Sample interval in the header: NOT found. Only the time column carries it.
- Row limits / file splitting: PS6 manual "up to 1 million samples" for
  csv/txt (VERIFIED, 2014). mjt.me.uk: truncated at 1,048,576 rows with no
  warning (VERIFIED by tool summary of the page, one user report). PS7 limit
  unknown. Multiple buffers: separate files in a directory (manual, see 2.1).
- 2204A streaming vs block difference in export: NOT FOUND. Not documented in
  anything I could open. PicoLog is a separate product; I found no PicoLog
  CSV documentation at all.
- Practical consequence: a long battery recording exported from PicoScope may
  silently stop at about 1.05 M rows. The importer should report the row
  count and the last timestamp so the user can see truncation.

## 3. What our importer should accept

Keep it minimal and refuse the rest. Everything here is justified by the
evidence above; items marked (inference) are not directly verified.

Accept:

1. Text file, UTF-8, with or without BOM; also tolerate a Latin-1/cp1252 fall
   back only if UTF-8 decode fails (inference: encoding unknown). Do not
   attempt UTF-16 unless a real file shows it; refuse with a clear message.
2. Delimiter: sniff from the first non-empty line among comma, semicolon,
   tab. (Manual: comma and tab; ps_signal second-hand: semicolon.)
3. Header block: first line = column names; the next line, if its first cell
   matches `^\(?[a-zA-Zµ]+\)?$` (a unit like "(ms)", "(s)", "(us)"), is the
   units row; then skip any following lines that are empty or non-numeric
   until the first line whose first two cells parse as numbers. (Evidence: 3
   header lines in three independent sources; the content of line 3 is
   unknown, so skip by content, not by count.)
4. Time column = first column. Unit taken from the units row: s, ms, us
   (also accept the micro sign and "u"), ns. If the units row is missing:
   refuse unless the user passes an explicit unit. (Evidence: Monash code
   handles s/ms/us; forum complaint that labels may not match the numbers,
   SECOND-HAND, so also run the cross-check below.)
5. Voltage: second column, unit V, mV, uV (units row). Convert to V.
   Exactly one data column accepted. If more than one data column exists,
   require the user to name which column is the battery voltage; do not guess
   from "Channel A" (column-order bug report is SECOND-HAND).
6. Numbers: parse with point decimal by default. Accept decimal comma only if
   the delimiter is semicolon or tab and every numeric cell has a comma and
   no point. With a comma delimiter, refuse comma decimals (ambiguous).
7. Special tokens: "Infinity", "-Infinity", the infinity symbol (U+221E) and
   "-" + that symbol (VERIFIED in Monash docstring), plus empty cells and
   "NaN" (inference), are treated as invalid samples: keep the row, mark the
   voltage missing, count them and report the count. Do not interpolate
   silently.
8. Time axis checks: require strictly increasing time. Compute median
   delta-t; derive sample rate = 1/median. If the user supplied an expected
   rate, warn when it differs by more than 1 percent (inference: uniform
   spacing is likely but unverified, so the check is the safeguard). Warn
   (do not refuse) if more than 1 percent of deltas differ from the median by
   more than 1 percent. Time may start negative; do not require zero start.
9. Truncation hint: if row count is 1,048,576 or 1,000,000 (the documented
   caps), warn that the export may have been truncated.

Refuse (with a plain error naming the reason):

- Files with no recognisable numeric block, or fewer than two numeric columns.
- Time column that is not monotonically increasing, or with unit that cannot
  be determined.
- More than one data column without an explicit column choice.
- UTF-16 / binary content, .psdata, .mat (not text CSV; tell the user to use
  File > Save As > CSV).
- Mixed delimiters inside the data block.
- Voltage values outside a sane battery range after conversion (for example
  below -1 V or above 60 V): refuse or require an explicit override, because a
  wrong unit row (mV read as V) is the most likely silent failure.

## 4. Open questions that only a real file can answer

1. Exact three header lines: is line 3 blank, or something else? Exact text of
   line 1 ("Time", "Channel A"?) and line 2 ("(ms)"? "(s)"?).
2. How PS7 picks the time unit (auto from capture length, or fixed per scope
   timebase) and whether it is the same for a 2204A in block vs streaming.
3. Decimal separator and delimiter on this user's Windows locale (a real
   test export on the user's PC settles locale behaviour).
4. File encoding and BOM; how the micro sign and infinity symbol are written.
5. Number format and precision (digits, scientific notation for time).
6. Whether time is trigger-relative (negative start) in a streaming capture.
7. Whether PS7 truncates at about 1 M rows or splits files; what happens for
   a long 2204A streaming recording.
8. Whether a trailing delimiter appears on each line.
9. Whether Copy as text (PS7) matches the saved CSV.
10. Whether overrange samples appear as Infinity, empty, or a number on a
    2204A at the range limits (a 12 V battery on the 20 V range is within
    range; on 10 V or lower it would clip).
11. Whether sampling spacing is exactly constant in the exported time column
    (compare consecutive deltas on a real file).

Cheapest way to close all of these: have the owner save one 10-second capture
from PicoScope 7 as CSV and one as TXT, then share only the first 3 header
lines and 5 data rows. Do not commit whole recordings (repo rule: no
recordings in the repository); build synthetic test fixtures from those lines.

Licence note: the Monash reader is GPL v3. This document quotes only the
literal tokens it looks for (facts about the file format). Do not copy its
code into the importer (repo rule: no code or wording from GPL projects).

## 5. Example rows

No example row could be verified. I did not obtain a single line of an actual
PicoScope-exported file: the Pico forum pages that reportedly show header
blocks returned HTTP 403, and no manual I opened prints a sample. Per the
research rules, no invented header is shown here as a real export.

The only literal strings that are VERIFIED, from parser source (not file
content):

- From https://monashspa.readthedocs.io/en/latest/_modules/monashspa/common/picoscope.html
  (code, not a file): time unit tokens `'(ms)'`, `'(us)'`, `'(s)'`; overrange
  tokens `'Infinity'`, `'-Infinity'`, `'∞'`, `'-∞'`.
- From the same file: `skiprows=[1,2]` (units row is file line 2, third line
  also skipped).
- From a search-result summary only (NOT opened, SECOND-HAND): units row
  "(ms);(mV)" from ps_signal at https://pypi.org/project/ps-signal/0.1.8/
  (the page body failed to load for me).

## 6. Sources (all accessed 2026-12-13)

| URL | Opened? | What it gave |
|---|---|---|
| https://www.datatec.eu/media/30/43/59/1764592228/Pico-PicoScope-7-Software-User-manual-HB-1_DE.pdf | Yes (text extracted) | PS7 Save dialog: CSV/TXT description, All/Current/range buffers, Copy as text |
| https://www.batronix.com/files/Pico/PicoScope2000/Downloads/PicoScope_6_Training_Manual.pdf | Yes (text extracted) | PS6 formats table, 1 M sample cap, buffer saving |
| https://www.picotech.com/download/manuals/PicoScopeUSBStreaming.pdf | Yes (text extracted) | PS6 streaming 1 MS/s limit, block-mode switch (2009) |
| https://monashspa.readthedocs.io/en/latest/_modules/monashspa/common/picoscope.html | Yes | Reader code: units row, skiprows, Infinity tokens |
| https://gist.github.com/AllanLRH/850f7aa6decd5eac329d | Yes | MATLAB reader, "Three header lines" |
| https://www.mjt.me.uk/posts/picoscope-csv-size-limits/ | Yes (tool summary) | 3 header lines + 1,048,576 data rows truncation |
| https://www.picoauto.com/library/picoscope/save | Yes | Only says CSV is a supported save format |
| https://www.picotech.com/support/viewtopic.php?p=41745 | NO (403); search summary only | "(s) (V)" header, e-6 complaint |
| https://www.picotech.com/support/topic5048.html | NO (403); search summary only | Channel order vs header names |
| https://www.picotech.com/support/viewtopic.php?p=71041 | NO (403); search summary only | Comma-as-decimal locale thread |
| https://pypi.org/project/ps-signal/0.1.8/ | NO (page failed to load); search summary only | Semicolon, "(ms);(mV)", PS 6.14.x |
| https://www.picoauto.com/support/viewtopic.php?p=100903 | Yes | Unrelated (math channel delimiter); no CSV info |
| https://gist.github.com/anderzzz/ba2ca04ed4e52c140ba567ceec30dde8 | Yes | Unrelated generic file (semicolon, skiprows=37); not shown to be a PicoScope file |

Not found at all: any PicoLog CSV documentation, any 2204A-specific export
note, any PS7 help page describing header lines or locale handling.
