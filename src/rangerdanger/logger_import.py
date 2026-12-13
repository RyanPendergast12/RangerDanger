"""Import a voltage recording from a separate fast logger (for example a PicoScope on the battery posts).

Read-only with respect to the vehicle: this module reads a file and writes the local database. It imports nothing that
can reach the adapter. Samples keep the logger's own timestamps; only `imports.offset_s` places them in a session.
No diagnostic rule and no threshold uses this data.
"""
from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import math
import re
import statistics
import unicodedata
from array import array
from collections.abc import Iterator
from pathlib import Path

from .protocol.signals import SIGNALS
from .store import Store, now_iso, parse_id, public_id

SIGNAL = "logger_voltage"
MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 2_000_000
CHUNK = 20_000
IRREGULAR = 0.01  # data-quality note only: a sample interval more than 1% off the median is worth a look
# Values are converted with ONE division (float(text) / 1000), which is closer to the decimal in the file than
# multiplying by 1e-3. The *_SCALE tables are only for the provenance column scale_to_volts.
TIME_DIV = {"s": 1, "ms": 1000, "us": 1_000_000, "ns": 1_000_000_000}
VOLT_DIV = {"v": 1, "mv": 1000, "uv": 1_000_000}
MAX_HEADER = 1000  # longest header, units or first data line accepted
MAX_TEXT = 100  # longest device, channel or file name kept
_UNIT_ALIASES = {"\u00b5s": "us", "\u03bcs": "us", "u": "us", "\u00b5v": "uv", "\u03bcv": "uv", "sec": "s",
                 "volt": "v", "volts": "v"}


class ImportRejected(ValueError):
    """The file or the request is not acceptable. Nothing was written."""


class DuplicateImport(ImportRejected):
    def __init__(self, existing: int, file_name: str) -> None:
        self.existing = existing
        super().__init__(f"this file is already imported as {public_id('imports', existing)} ({file_name}). "
                         f"Remove that import first (logger remove {existing}) to import it again")


def _unit(cell: str) -> str:
    u = cell.strip().strip("()[]").strip().lower()
    return _UNIT_ALIASES.get(u, u)


_UNIT_CELL = re.compile(r"^\(?[a-zA-Z\u00b5\u03bc]{1,6}\)?$")
_OVERRANGE = {"infinity", "-infinity", "inf", "-inf", "\u221e", "-\u221e", "nan", ""}


def _clean(text: str, cap: int = MAX_TEXT) -> str:
    """Untrusted text from a file name, header or the command line: no control, bidi or format characters."""
    kept = "".join(c for c in text if unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Zl", "Zp"))
    return kept.strip()[:cap]


def _number(cell: str, line: int, what: str, comma: bool) -> float:
    text, shown = cell.strip(), repr(cell[:40])
    if text.lower() in _OVERRANGE:
        raise ImportRejected(f"line {line}: {what} {shown} is missing or overrange (not a finite number). "
                             "Record again on a larger voltage range; samples are never filled in")
    if comma:
        if "." in text:
            raise ImportRejected(f"line {line}: {what} {shown} mixes decimal point and decimal comma")
        text = text.replace(",", ".")
    if not text.isascii() or "_" in text:  # float() would accept underscores and non-ASCII digits
        raise ImportRejected(f"line {line}: {what} {shown} is not a number")
    try:
        x = float(text)
    except ValueError:
        raise ImportRejected(f"line {line}: {what} {shown} is not a number") from None
    if not math.isfinite(x):
        raise ImportRejected(f"line {line}: {what} {shown} is not finite")
    return x


def _load(path: Path, max_bytes: int) -> tuple[str, str, str]:
    """Read the file ONCE. Returns (sha256 of those bytes, decoded text, encoding); parsing uses the same text."""
    with open(path, "rb") as f:
        data = f.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ImportRejected(f"file is larger than the {max_bytes} byte limit")
    if not data:
        raise ImportRejected("file is empty")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        raise ImportRejected("file is UTF-16; save the export as CSV (UTF-8 or ANSI) from PicoScope")
    if b"\x00" in data:
        raise ImportRejected("file contains NUL bytes: it is binary (.psdata or .mat?) or UTF-16, not CSV text")
    digest = hashlib.sha256(data).hexdigest()
    try:
        return digest, data.decode("utf-8-sig"), "utf-8-sig"
    except UnicodeDecodeError:
        pass
    try:
        return digest, data.decode("cp1252"), "cp1252"  # ANSI export
    except UnicodeDecodeError:
        raise ImportRejected("file is not readable text (UTF-8 or Windows ANSI); save the export as CSV") from None


def parse_rows(text: str, *, time_unit: str | None = None, channel: str | None = None,
               voltage_unit: str | None = None, max_rows: int = MAX_ROWS
               ) -> tuple[dict, Iterator[tuple[int, float, float]]]:
    """Return (format info, iterator of (line, t_seconds, volts)). Strict: anything ambiguous is refused.

    Shape (from docs/research/PICOSCOPE-CSV-FORMATS.md, which could not verify a real file): a header row of
    column names (first column time), an optional units row such as (ms),(mV), optional blank lines, then numeric
    rows. The first line after those MUST be a number: a bad first sample is refused, never skipped. Delimiter
    comma, semicolon or tab; decimal comma only with semicolon or tab. Time unit s, ms, us or ns and voltage unit
    V, mV or uV must be in the file or passed by the user.
    """
    lines = enumerate(io.StringIO(text, newline=""), 1)
    head = units = first = None
    for n, raw in lines:
        ln = raw.rstrip("\r\n")
        if not ln.strip():
            continue
        if len(ln) > MAX_HEADER:
            raise ImportRejected(f"line {n}: longer than {MAX_HEADER} characters; this is not a logger CSV")
        if head is None:
            head = (n, ln)
            delim = max(",;\t", key=lambda d: ln.count(d))
            if ln.count(delim) == 0:
                raise ImportRejected(f"line {n}: no delimiter found; expected comma, semicolon or tab separated columns")
            names = [c.strip() for c in ln.split(delim)]
            if len(names) < 2:
                raise ImportRejected("need a time column and at least one voltage column")
            continue
        cells = [c.strip() for c in ln.split(delim)]
        if units is None and len(cells) == len(names) and all(_UNIT_CELL.match(c) for c in cells if c):
            units = cells
            continue
        first = (n, cells)
        break
    if head is None:
        raise ImportRejected("file has no content")
    if first is None:
        raise ImportRejected("no numeric data rows found after the header; is this a PicoScope CSV export?")
    comma = delim != "," and any("," in c for c in first[1]) and not any("." in c for c in first[1])
    _number(first[1][0], first[0], "time", comma)  # the first sample is data: it is validated, never skipped
    skip_to = first[0] - 1

    found_t = _unit(units[0]) if units else _unit(names[0].partition("(")[2].partition(")")[0])
    tu = (time_unit or found_t).lower()
    if tu not in TIME_DIV:
        raise ImportRejected("cannot tell the time unit; pass --time-unit s, ms, us or ns" if not tu else
                             f"time unit {tu!r} is not supported; pass --time-unit s, ms, us or ns")
    cols = {i: nm for i, nm in enumerate(names) if i > 0 and nm}
    shown = ", ".join(_clean(c, 40) for c in cols.values())
    if channel:
        match = [i for i, nm in cols.items() if nm.split("(")[0].strip().lower() == channel.strip().lower()]
        if len(match) != 1:
            raise ImportRejected(f"channel {_clean(channel, 40)!r} not found; columns are: {shown}")
        col = match[0]
    elif len(cols) == 1:
        col = next(iter(cols))
    else:
        raise ImportRejected(f"several voltage columns ({shown}); pass --channel NAME")
    raw_v = (units[col] if units else names[col].partition("(")[2].partition(")")[0]).strip("()[] ")
    vu = (voltage_unit or _unit(raw_v)).lower()
    if vu not in VOLT_DIV:
        raise ImportRejected("cannot tell the voltage unit; pass --voltage-unit v, mv or uv" if not vu else
                             f"voltage unit {_clean(vu, 20)!r} is not supported; pass --voltage-unit v, mv or uv")
    literal = {"v": "V", "mv": "mV", "uv": "uV"}[vu] if voltage_unit else _clean(raw_v, 20)  # the file's own token
    info = {"format": "picoscope-style-csv", "channel": _clean(names[col].partition("(")[0].strip() or names[col]),
            "unit_original": literal, "scale_to_volts": 1 / VOLT_DIV[vu], "time_unit": tu,
            "time_unit_forced": bool(time_unit and found_t and time_unit.lower() != found_t)}
    t_div, v_div = TIME_DIV[tu], VOLT_DIV[vu]

    def rows_iter() -> Iterator[tuple[int, float, float]]:
        blank = None
        try:
            reader = csv.reader(itertools.islice(io.StringIO(text, newline=""), skip_to, None), delimiter=delim)
            for n, cells in enumerate(reader, first[0]):
                if not any(c.strip() for c in cells):
                    blank = blank or n  # fine at the end of the file, an error if data follows
                    continue
                if blank:
                    raise ImportRejected(f"line {blank}: blank line inside the data")
                if len(cells) != len(names):
                    raise ImportRejected(f"line {n}: {len(cells)} columns, expected {len(names)}")
                if n - first[0] + 1 > max_rows:
                    raise ImportRejected(f"more than {max_rows} rows")
                yield (n, _number(cells[0], n, "time", comma) / t_div, _number(cells[col], n, "voltage", comma) / v_div)
        except csv.Error as exc:
            raise ImportRejected(f"file is not valid CSV: {exc}") from None
    return info, rows_iter()


def _checked(rows: Iterator[tuple[int, float, float]], stats: dict) -> Iterator[tuple[int, float, float]]:
    lo, hi = SIGNALS[SIGNAL].lo, SIGNALS[SIGNAL].hi
    last, dts = None, stats["dts"]
    for line, t, v in rows:
        if not math.isfinite(t):
            raise ImportRejected(f"line {line}: time is not finite")
        if not lo <= v <= hi:
            raise ImportRejected(f"line {line}: voltage {v:g} V is outside the plausible {lo:g}..{hi:g} V")
        if last is not None:
            if t <= last:
                raise ImportRejected(f"line {line}: time {t:g} s does not increase (previous {last:g} s); "
                                     "timestamps must be strictly increasing")
            dts.append(t - last)
        else:
            stats["first"] = t
        last = t
        stats["n"] += 1
        stats["last"] = t
        yield line, t, v


def _finish_stats(stats: dict) -> dict:
    if stats["n"] < 2:
        raise ImportRejected("need at least 2 samples")
    med = statistics.median(stats["dts"])
    dev = max(abs(d - med) for d in stats["dts"]) / med
    return {"samples": stats["n"], "t_src_first": stats["first"], "t_src_last": stats["last"], "interval_s": med,
            "rate_hz": 1 / med, "max_interval_dev": dev}


def import_csv(store: Store, path: str | Path, session: str | int, *, offset_s: float | None = None,
               device: str | None = None, channel: str | None = None, time_unit: str | None = None,
               voltage_unit: str | None = None, dry_run: bool = False, max_rows: int = MAX_ROWS,
               max_bytes: int = MAX_BYTES) -> dict:
    """Validate and store one recording. All or nothing: any error leaves the database unchanged."""
    path = Path(path)
    if offset_s is not None and not math.isfinite(offset_s):
        raise ImportRejected("offset must be a finite number of seconds")
    n = parse_id("sessions", session)
    sess = store.one("SELECT n, status, synthetic FROM sessions WHERE n=?", n)
    if sess is None:
        raise KeyError(f"session {session} not found")
    if sess["status"] == "running":
        raise ImportRejected(f"session {public_id('sessions', n)} is still recording; import after it ends")
    if not path.is_file():
        raise ImportRejected(f"{path.name}: no such file")
    digest, text, encoding = _load(path, max_bytes)
    if dup := store.one("SELECT n, file_name FROM imports WHERE sha256=?", digest):
        raise DuplicateImport(dup["n"], dup["file_name"])
    info, rows = parse_rows(text, time_unit=time_unit, channel=channel, voltage_unit=voltage_unit, max_rows=max_rows)
    file_name = _clean(path.name) or "file"
    stats = {"n": 0, "dts": array("d"), "first": 0.0, "last": 0.0}
    meta = {"session": n, "kind": "logger_voltage", "signal": SIGNAL, "file_name": file_name, "sha256": digest,
            "imported_at": now_iso(), "format": info["format"], "device": _clean(device or "") or "unknown",
            "channel": info["channel"], "unit_original": info["unit_original"], "scale_to_volts": info["scale_to_volts"],
            "offset_s": 0.0 if offset_s is None else float(offset_s), "aligned": int(offset_s is not None),
            "synthetic": int(bool(sess["synthetic"]))}
    warnings: list[str] = []
    if dry_run:
        for _ in _checked(rows, stats):
            pass
        result = meta | _finish_stats(stats)
    else:
        with store.transaction() as db:
            current = db.execute("SELECT status FROM sessions WHERE n=?", (n,)).fetchone()
            if current is None or current["status"] == "running":
                raise ImportRejected(f"session {public_id('sessions', n)} is missing or still recording")
            if (dup := db.execute("SELECT n, file_name FROM imports WHERE sha256=?", (digest,)).fetchone()):
                raise DuplicateImport(dup["n"], dup["file_name"])
            cols = [k for k in meta]
            import_id = db.execute(f"INSERT INTO imports({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                                   [meta[k] for k in cols]).lastrowid
            chunk = []
            for seq, (_, t, v) in enumerate(_checked(rows, stats)):
                chunk.append((import_id, seq, t, v))
                if len(chunk) >= CHUNK:
                    db.executemany("INSERT INTO logger_samples VALUES(?,?,?,?)", chunk)
                    chunk = []
            db.executemany("INSERT INTO logger_samples VALUES(?,?,?,?)", chunk)
            result = meta | _finish_stats(stats)
            fin = ("samples", "t_src_first", "t_src_last", "interval_s", "rate_hz", "max_interval_dev")
            db.execute(f"UPDATE imports SET {','.join(f'{k}=?' for k in fin)} WHERE n=?",
                       [result[k] for k in fin] + [import_id])
            sid = public_id("sessions", n)
            db.execute("INSERT INTO events(session,t,kind,data) VALUES(?,?,?,?)",
                       (n, result["t_src_first"] + meta["offset_s"], "logger_import", json.dumps(
                           {"import": import_id, "file_name": file_name, "sha256": digest,
                            "offset_s": meta["offset_s"], "rows": result["samples"]})))
            db.execute("INSERT INTO audit(at,kind,detail) VALUES(?,?,?)",
                       (now_iso(), "logger_import", f"{import_id} {file_name} -> {sid}, {result['samples']} rows, "
                                                    f"offset {meta['offset_s']:g} s"[:500]))
        result["import_id"] = import_id
    if result["max_interval_dev"] > IRREGULAR:
        warnings.append(f"sample interval is irregular (up to {result['max_interval_dev']:.0%} from the median); "
                        "check the export")
    if not meta["aligned"]:
        warnings.append("NOT ALIGNED: no offset was given, so logger time 0 is shown at session time 0")
    if info["time_unit_forced"]:
        warnings.append(f"time unit forced to {time_unit}; the file says otherwise")
    if encoding == "cp1252":
        warnings.append("file is not UTF-8; read as Windows ANSI (cp1252)")
    if result["samples"] in (1_000_000, 1_048_576):
        warnings.append(f"{result['samples']} rows is a known PicoScope export cap; the export may be truncated")
    return result | {"session_id": public_id("sessions", n), "synthetic": bool(meta["synthetic"]),
                     "dry_run": dry_run, "warnings": warnings}


def realign(store: Store, import_id: int, offset_s: float) -> dict:
    """Metadata only: the stored samples and their logger timestamps are not touched."""
    if not math.isfinite(offset_s):
        raise ImportRejected("offset must be a finite number of seconds")
    row = store.one("SELECT n, session, file_name, offset_s FROM imports WHERE n=?", import_id)
    if row is None:
        raise KeyError(f"import {import_id} not found")
    with store.transaction() as db:
        db.execute("UPDATE imports SET offset_s=?, aligned=1 WHERE n=?", (float(offset_s), import_id))
        db.execute("INSERT INTO audit(at,kind,detail) VALUES(?,?,?)",
                   (now_iso(), "logger_realign", f"{import_id}: offset {row['offset_s']:g} -> {offset_s:g} s"))
    return {"import_id": import_id, "offset_s": float(offset_s), "aligned": True}


def remove_import(store: Store, import_id: int) -> dict:
    row = store.one("SELECT n, file_name, samples FROM imports WHERE n=?", import_id)
    if row is None:
        raise KeyError(f"import {import_id} not found")
    with store.transaction() as db:
        db.execute("DELETE FROM logger_samples WHERE import_id=?", (import_id,))
        db.execute("DELETE FROM imports WHERE n=?", (import_id,))
        db.execute("INSERT INTO audit(at,kind,detail) VALUES(?,?,?)",
                   (now_iso(), "logger_remove", f"{import_id} {row['file_name']} ({row['samples']} rows)"))
    return {"import_id": import_id, "removed_rows": row["samples"]}
