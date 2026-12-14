"""Parsing for ELM327-style text and SAE J1979 payloads on J1850/ISO (non-CAN) buses."""
from __future__ import annotations

import re
from dataclasses import dataclass

# Replies that mean "no usable answer". Compared after removing spaces.
ERROR_REPLIES = {
    "NODATA": "no_data",
    "UNABLETOCONNECT": "unable_to_connect",
    "BUSBUSY": "bus_error",
    "BUSERROR": "bus_error",
    "FBERROR": "bus_error",
    "CANERROR": "bus_error",
    "DATAERROR": "data_error",
    "<DATAERROR": "data_error",
    "<RXERROR": "data_error",
    "BUFFERFULL": "buffer_full",
    "BUFFERSMALL": "buffer_full",  # Vgate wording (changelog 2.2.76)
    "BUFSMALL": "buffer_full",  # Vgate wording (changelog 2.2.84)
    "STOPPED": "stopped",
    "LVRESET": "low_voltage_reset",
    "LPALERT": "low_power",
    "ACTALERT": "low_power",
    "ERR": "adapter_error",
    "?": "unknown_command",
}
_HEX = re.compile(r"^[0-9A-F]+$")


class ProtocolError(Exception):
    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


def crc8_j1850(data: bytes) -> int:
    crc = 0xFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1D) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc ^ 0xFF


def checksum_ok(frame: bytes, protocol: str) -> bool:
    if protocol in ("1", "2"):
        return crc8_j1850(frame[:-1]) == frame[-1]
    return sum(frame[:-1]) & 0xFF == frame[-1]


@dataclass(frozen=True)
class Frame:
    source: int  # module address, 0x10 = PCM
    data: bytes  # starts with the response mode byte


def clean_lines(text: str) -> list[str]:
    out = []
    for line in text.replace(">", "").replace("\x00", "").splitlines():
        compact = line.replace(" ", "").upper().strip()
        compact = compact.removeprefix("SEARCHING...").removeprefix("BUSINIT:...OK").removeprefix("BUSINIT:OK")
        if compact:
            out.append(compact)
    return out


def parse_frames(text: str, protocol: str = "1") -> list[Frame]:
    """Parse a headers-on reply. Raises ProtocolError for adapter errors or damaged frames.

    Protocols 1-5 (J1850 and ISO 9141/14230) share the 3-byte header + checksum layout.
    CAN (6+) needs ISO-TP reassembly and is refused rather than guessed at.
    """
    if protocol not in ("1", "2", "3", "4", "5"):
        raise ProtocolError("unsupported_protocol", f"protocol {protocol} has no parser yet")
    frames = []
    for line in clean_lines(text):
        for key, kind in ERROR_REPLIES.items():
            if line == key or (len(key) > 3 and key in line):
                raise ProtocolError(kind, line)
        if line.startswith("BUSINIT"):
            raise ProtocolError("bus_error", line)
        if not _HEX.match(line) or len(line) % 2:
            raise ProtocolError("malformed", line[:40])
        raw = bytes.fromhex(line)
        if len(raw) < 5:
            raise ProtocolError("malformed", line[:40])
        if checksum_ok(raw, protocol):
            body = raw[:-1]
        elif len(raw) > 5 and checksum_ok(raw[:-1], protocol):
            body = raw[:-2]  # some adapters append the J1850 in-frame response byte
        else:
            raise ProtocolError("checksum", line[:40])
        frames.append(Frame(source=body[2], data=body[3:]))
    if not frames:
        raise ProtocolError("empty")
    return frames


def payloads(frames: list[Frame], mode: int, pid: int | None = None) -> list[tuple[int, bytes]]:
    """(source, data after mode/pid) for the frames that answer this exact request."""
    out = []
    for f in frames:
        if f.data[0] != mode + 0x40:
            continue
        if pid is None:
            out.append((f.source, f.data[1:]))
        elif len(f.data) > 1 and f.data[1] == pid:
            out.append((f.source, f.data[2:]))
    if not out:
        raise ProtocolError("unexpected_reply", f"no answer for mode {mode:02X}")
    return out


_DTC_LETTER = "PCBU"


def decode_dtc(a: int, b: int) -> str:
    return f"{_DTC_LETTER[a >> 6]}{(a >> 4) & 3}{a & 0xF:X}{b:02X}"


def encode_dtc(code: str) -> bytes:
    a = _DTC_LETTER.index(code[0]) << 6 | int(code[1]) << 4 | int(code[2], 16)
    return bytes([a, int(code[3:], 16)])


def decode_dtc_list(data: bytes) -> list[str]:
    """J1850 Mode $03/$07: three DTCs per message, zero padded, no count byte."""
    return [decode_dtc(data[i], data[i + 1]) for i in range(0, len(data) - 1, 2) if data[i] or data[i + 1]]


CONTINUOUS = [("misfire", 0), ("fuel_system", 1), ("components", 2)]
NON_CONTINUOUS = ["catalyst", "heated_catalyst", "evap", "secondary_air", "ac_refrigerant",
                  "o2_sensor", "o2_heater", "egr"]


def decode_readiness(data: bytes) -> dict:
    """Mode $01 PID $01: MIL, stored code count and monitor readiness."""
    if len(data) != 4:
        raise ValueError("readiness must be 4 bytes")
    a, b, c, d = data
    monitors = {}
    for name, bit in CONTINUOUS:
        sup = bool(b & (1 << bit))
        monitors[name] = "unsupported" if not sup else "incomplete" if b & (1 << (bit + 4)) else "complete"
    for bit, name in enumerate(NON_CONTINUOUS):
        sup = bool(c & (1 << bit))
        monitors[name] = "unsupported" if not sup else "incomplete" if d & (1 << bit) else "complete"
    return {"mil": bool(a & 0x80), "dtc_count": a & 0x7F, "monitors": monitors}


def encode_readiness(mil: bool, count: int, monitors: dict[str, str]) -> bytes:
    b = c = d = 0
    for name, bit in CONTINUOUS:
        if monitors.get(name, "unsupported") != "unsupported":
            b |= 1 << bit | (monitors[name] == "incomplete") << (bit + 4)
    for bit, name in enumerate(NON_CONTINUOUS):
        if monitors.get(name, "unsupported") != "unsupported":
            c |= 1 << bit
            d |= (monitors[name] == "incomplete") << bit
    return bytes([(0x80 if mil else 0) | count, b, c, d])


def decode_vin(chunks: list[bytes]) -> str:
    """Mode $09 PID $02 on J1850: five messages of sequence number + 4 bytes, left padded with 00."""
    ordered = sorted((c for c in chunks if len(c) == 5), key=lambda c: c[0])
    if [c[0] for c in ordered] != [1, 2, 3, 4, 5]:
        raise ProtocolError("malformed", "incomplete VIN message set")
    vin = b"".join(c[1:] for c in ordered).lstrip(b"\x00").decode("ascii", "replace")
    if not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", vin):
        raise ProtocolError("malformed", "VIN failed validation")
    return vin


def decode_mode06(data: bytes) -> dict | None:
    """Non-CAN Mode $06: CID, value, limit. Scaling is manufacturer specific, so values stay raw."""
    if len(data) < 5:
        return None
    value, limit = int.from_bytes(data[1:3], "big"), int.from_bytes(data[3:5], "big")
    is_min = bool(data[0] & 0x80)
    return {"component": f"{data[0] & 0x7F:02X}", "value": value, "limit": limit,
            "limit_type": "min" if is_min else "max", "passed": value >= limit if is_min else value <= limit}


def mask_vin(vin: str) -> str:
    """Keep only the type-identifying characters; drop the serial number."""
    return vin[:8] + "*" + vin[9:11] + "******"
