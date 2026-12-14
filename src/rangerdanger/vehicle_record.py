"""The vehicle record: the public profile, the optional local owner file and live measurements, merged read-only.

Every field carries an evidence class and a source. `verified_on_vehicle` stays false until something was MEASURED by a
real (not synthetic, not simulator) session. The local file is untrusted text: it is size-capped, parsed with
`yaml.safe_load`, stripped of control and bidi characters, and refused if it holds anything shaped like a VIN. Its
content goes to the record and to the owner-context lookup, and nowhere else (no logs, audit, exports or reports).
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import yaml

from . import config

EVIDENCE_CLASSES = ("MEASURED", "OWNER-REPORTED", "MANUFACTURER-CONFIRMED", "AUTHORITATIVE-RESEARCH",
                    "COMMUNITY-REPORTED", "UNVERIFIED-ASSUMPTION")
MAX_BYTES = 64 * 1024
LOCAL_SOURCE = "local owner file (data/vehicle-local/ranger.yaml), unverified"
EXAMPLE_SOURCE = "EXAMPLE file with placeholder values; it says nothing about a real truck"
MAX_NODES = 5000  # the schema is small; anything bigger is hostile
MAX_DEPTH = 12
# VIN-like: 17 characters of the VIN alphabet (no I, O, Q) holding at least one digit AND one letter. A 17-character
# all-letter or all-digit string is not treated as a VIN (documented in VEHICLE-COMPATIBILITY.md section 8).
_WINDOW = re.compile(r"(?=([A-HJ-NPR-Z0-9]{17}))")
_RUN = re.compile(r"[A-Za-z0-9]+")
# Spaced out or grouped text ("1 F T Y ...", "1FTYR-44U5-4PA12345"): tokens of at most 8 characters joined by single
# spaces, hyphens, dots or underscores. Plain words (4 or more letters, no digit) end a run, to keep notes usable.
_SPACED = re.compile(r"[A-Za-z0-9]{1,8}(?:[ \t\-._][A-Za-z0-9]{1,8})+")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_LIST_MAX = 20


def overlay_path() -> Path:
    return config.DATA_DIR / "vehicle-local" / "ranger.yaml"


def _txt(value: object, limit: int = 200) -> str | None:
    """Printable text only, capped. Control, bidi and other format characters are dropped."""
    if value is None or isinstance(value, (dict, list, set, bytes)):
        return None
    text = "".join(c for c in _fold(str(value)) if c.isprintable())[:limit].strip()
    return text or None


def _num(value: object, lo: float, hi: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= value <= hi:
        return None
    return value


def _date(value: object) -> str:
    text = _txt(value, 10)
    return text if text and _DATE.match(text) else "unknown"


def _fold(text: str) -> str:
    """NFKC (full-width digits become ASCII) and drop format and control characters (zero-width, soft hyphen, bidi)."""
    folded = unicodedata.normalize("NFKC", text)
    return "".join(c for c in folded if unicodedata.category(c) not in ("Cf", "Cc") or c in "\n\t")


def _window_hit(token: str, shaped: bool = False) -> bool:
    """`shaped`: for text that was spaced out or split, also demand the North American truck shape (last 4 digits)."""
    for m in _WINDOW.finditer(token.upper()):
        w = m[1]
        if any(c.isdigit() for c in w) and any(c.isalpha() for c in w) and (not shaped or w[-4:].isdigit()):
            return True
    return False


def _word(token: str) -> bool:
    return len(token) >= 4 and token.isalpha()


def _vin_like(text: str) -> bool:
    """True if the text holds a VIN-shaped string, however it was disguised. Never returns the string."""
    folded = _fold(text)
    if any(_window_hit(r) for r in _RUN.findall(folded)):  # also inside a longer token
        return True
    for m in _SPACED.finditer(folded):
        run: list[str] = []
        for tok in re.split(r"[ \t\-._]", m[0]) + [None]:
            if tok is None or _word(tok):
                if run and _window_hit("".join(run), shaped=True):
                    return True
                run = []
            else:
                run.append(tok)
    return False


def _scalars(node: object):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _scalars(k)
            yield from _scalars(v)
    elif isinstance(node, (list, tuple, set)):
        for v in node:
            yield from _scalars(v)
    elif node is not None:
        yield str(node)


def _single(x: object) -> str | None:
    """A scalar that is one alphanumeric token (a fragment of something longer), else None."""
    t = _fold(str(x)) if x is not None and not isinstance(x, (dict, list, tuple, set)) else ""
    return t if t and t.isalnum() and t.isascii() else None


def _joined_siblings(node: object) -> bool:
    """A VIN split over neighbouring list items or mapping values: join runs of single-token siblings."""
    kids = list(node.values()) if isinstance(node, dict) else list(node) if isinstance(node, (list, tuple)) else []
    run: list[str] = []
    for k in kids + [None]:
        tok = _single(k)
        if tok is not None:
            run.append(tok)
            continue
        if len(run) > 1 and _window_hit("".join(run)):
            return True
        run = []
    return any(_joined_siblings(k) for k in kids if isinstance(k, (dict, list, tuple)))


def _holds_vin(raw: object) -> bool:
    return any(_vin_like(x) for x in _scalars(raw)) or _joined_siblings(raw)


class _OverlayLoader(yaml.SafeLoader):
    """safe_load without aliases, anchors, explicit tags or merge keys, and with caps on nodes and depth."""

    def __init__(self, stream) -> None:
        super().__init__(stream)
        self._nodes = self._depth = 0

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("aliases are not allowed")
        ev = self.peek_event()
        if getattr(ev, "anchor", None) is not None or getattr(ev, "tag", None) is not None:
            raise yaml.YAMLError("anchors and tags are not allowed")
        self._nodes += 1
        self._depth += 1
        if self._nodes > MAX_NODES or self._depth > MAX_DEPTH:
            raise yaml.YAMLError("the file is too large or too deeply nested")
        try:
            node = super().compose_node(parent, index)
        finally:
            self._depth -= 1
        if node.tag == "tag:yaml.org,2002:merge":
            raise yaml.YAMLError("merge keys are not allowed")
        return node


def _refused(message: str) -> dict:
    return {"status": "refused", "message": message, "example": False, "data": {}}


def _shape(raw: dict) -> dict:
    """Keep only the keys of the schema (VEHICLE-COMPATIBILITY.md section 8). Everything else is ignored."""
    owner = raw.get("owner_reported") if isinstance(raw.get("owner_reported"), dict) else {}
    battery = raw.get("battery") if isinstance(raw.get("battery"), dict) else {}
    odo = raw.get("odometer") if isinstance(raw.get("odometer"), dict) else {}

    def item(key: str) -> dict | None:
        v = owner.get(key)
        v = v if isinstance(v, dict) else {"value": v}
        value = _txt(v.get("value"), 80)
        return {"value": value, "basis": _txt(v.get("basis"), 200)} if value else None

    def listing(v: object) -> list:
        return v[:_LIST_MAX] if isinstance(v, list) else []

    incidents = []
    for e in listing(raw.get("incident_log")):
        if isinstance(e, dict) and (summary := _txt(e.get("summary"), 300)):
            incidents.append({"date": _date(e.get("date")), "summary": summary,
                              "attributed_to": _txt(e.get("attributed_to"), 100),
                              "source": _txt(e.get("source"), 40)})
    health = _txt(battery.get("health"), 120)
    return {
        "engine": item("engine"), "transmission_code": item("transmission_code"),
        "owner_notes": [t for n in listing(owner.get("notes")) if (t := _txt(n, 300))],
        "battery": {"model": _txt(battery.get("model"), 80), "rated_cca": _num(battery.get("rated_cca"), 0, 3000),
                    "installed_date": _date(battery.get("installed_date")),
                    "health": health or "unknown"},
        "odometer": {"km": _num(odo.get("km"), 0, 3e6), "as_of": _date(odo.get("as_of"))},
        "incident_log": incidents,
        "notes": [t for n in listing(raw.get("notes")) if (t := _txt(n, 300))],
    }


def load_overlay(path: Path | None = None, profile: str = "ford/ranger-2004") -> dict:
    """{"status": absent | loaded | refused, "message", "example", "data"}. A missing file is normal. Never raises."""
    try:
        return _load(path or overlay_path(), profile)
    except Exception:  # noqa: BLE001 - whatever goes wrong, the caller gets "refused", never an exception
        return _refused("The local owner file could not be used and was ignored.")


def _load(path: Path, profile: str) -> dict:
    try:
        if not path.is_file():
            return {"status": "absent", "message": "No local owner file. That is normal.", "example": False, "data": {}}
        if path.stat().st_size > MAX_BYTES:
            return _refused(f"The local owner file is larger than {MAX_BYTES // 1024} KiB and was not read.")
        with path.open("rb") as f:
            blob = f.read(MAX_BYTES + 1)
        if len(blob) > MAX_BYTES:
            return _refused(f"The local owner file is larger than {MAX_BYTES // 1024} KiB and was not read.")
        text = blob.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return _refused("The local owner file could not be read as UTF-8 text.")
    vin_msg = ("The local owner file was refused because it contains a 17-character VIN-like string. "
               "Remove it (RangerDanger never stores a VIN) and reload.")
    if _vin_like(text):  # on the raw text first, then on the parsed values, then on the shaped result
        return _refused(vin_msg)
    try:
        raw = yaml.load(text, Loader=_OverlayLoader)
    except yaml.YAMLError as exc:  # the error text can quote the file, so it is never passed on
        line = getattr(getattr(exc, "problem_mark", None), "line", None)
        return _refused("The local owner file is not valid YAML, or uses features that are not allowed (aliases, "
                        "anchors, tags, very deep or very large nesting)" + (f" (near line {line + 1})." if line is not None else "."))
    except (RecursionError, MemoryError, ValueError, OverflowError):
        return _refused("The local owner file uses values or nesting that are not allowed.")
    if not isinstance(raw, dict):
        return _refused("The local owner file must be a YAML mapping.")
    if _holds_vin(raw):
        return _refused(vin_msg)
    if _txt(raw.get("profile"), 60) not in (None, profile):
        return _refused("The local owner file belongs to a different vehicle profile and was ignored.")
    data = _shape(raw)
    if _holds_vin(data):  # cleaning can join text that was apart
        return _refused(vin_msg)
    return {"status": "loaded", "message": "Local owner file loaded. Every item in it is OWNER-REPORTED and unverified.",
            "example": raw.get("example_only") is True, "data": data}


def _field(key: str, label: str, value: object, evidence: str, source: str, **extra) -> dict:
    return {"key": key, "label": label, "value": value, "evidence": evidence, "source": source} | extra


def _measuring(caps: dict, synthetic: bool) -> bool:
    return bool(caps.get("discovered")) and not synthetic and not (caps.get("adapter") or {}).get("simulated")


def build_record(vehicle: dict, caps: dict, overlay: dict | None, last_session_synthetic: bool = False) -> dict:
    """Merge into one read-only record. `vehicle` is Queries.vehicle(), `caps` is Queries.capabilities()."""
    synthetic = bool(vehicle["synthetic"])
    prof = vehicle.get("profile_data") or {}
    src = f"public profile {vehicle.get('profile')}"
    fields: list[dict] = []
    add = fields.append
    for key, label in (("make", "Make"), ("model", "Model"), ("year", "Model year")):
        if prof.get(key) is not None:
            add(_field(key, label, prof[key], "UNVERIFIED-ASSUMPTION", f"{src} (generic, not confirmed on this truck)"))
    if prof.get("protocol"):
        add(_field("protocol", "Expected protocol", prof["protocol"], "AUTHORITATIVE-RESEARCH", src))
    for kind, label in (("engines", "Engine option"), ("transmissions", "Transmission option")):
        for e in prof.get(kind) or []:
            add(_field(f"{kind[:-1]}:{e.get('id') or e.get('code')}", label,
                       {k: e.get(k) for k in ("name", "status", "note")},
                       e.get("evidence", "UNVERIFIED-ASSUMPTION"), e.get("source", src)))
    for m in prof.get("modules") or []:
        add(_field(f"module:{m.get('name')}", "Module", {k: m.get(k) for k in ("address", "network", "reachable")},
                   m.get("evidence", "UNVERIFIED-ASSUMPTION"), m.get("source", src)))
    for name, svc in (prof.get("services") or {}).items():
        add(_field(f"service:{name}", "Expected service", svc, "UNVERIFIED-ASSUMPTION",
                   f"{src}; expectation only, nothing was checked on this truck"))
    engine = vehicle.get("engine")
    if synthetic:
        add(_field("engine", "Engine", engine, "UNVERIFIED-ASSUMPTION", "simulator setting (SYNTHETIC)"))
    elif engine and engine != "unconfirmed":
        add(_field("engine", "Engine", engine, "OWNER-REPORTED", "chosen in Settings"))
    else:
        add(_field("engine", "Engine", "unconfirmed", "UNVERIFIED-ASSUMPTION", "not chosen yet"))
    if not synthetic and vehicle.get("odometer_km"):
        add(_field("odometer_km", "Odometer", vehicle["odometer_km"], "OWNER-REPORTED", "typed in Settings"))

    measured = _measuring(caps, last_session_synthetic) and not synthetic
    if measured:
        ad = caps.get("adapter") or {}
        s = f"session {caps.get('session')}"
        add(_field("measured:adapter", "Adapter identity", {"profile": ad.get("profile_id"), "banner": ad.get("banner"),
                                                               "confidence": ad.get("identity_confidence")},
                   "MEASURED", f"{s}, what the adapter printed (not proof it is genuine)"))
        if ad.get("protocol_number"):
            add(_field("measured:protocol", "Protocol the adapter reports",
                       {"number": ad.get("protocol_number"), "name": ad.get("protocol_name")}, "MEASURED", s))
        if caps.get("pids"):
            add(_field("measured:pids", "Supported Mode $01 PIDs", caps["pids"], "MEASURED", s))
        if caps.get("modules"):
            add(_field("measured:modules", "Modules that answered", caps["modules"], "MEASURED", s))
        if caps.get("services"):
            add(_field("measured:services", "Diagnostic services", caps["services"], "MEASURED", s))
        if vehicle.get("vin_masked"):
            add(_field("measured:vin_masked", "VIN (masked)", vehicle["vin_masked"], "MEASURED", f"{s}, read over OBD"))
        if (hint := caps.get("engine_hint")) and hint.get("confidence") == "high":
            add(_field("measured:engine_hint", "Engine suggested by the VIN", hint, "MEASURED",
                       f"{s}; a suggestion only, the owner confirms in Settings"))
        elif hint:
            add(_field("measured:engine_hint", "Engine suggested by sensor layout", hint, "UNVERIFIED-ASSUMPTION", s))

    if synthetic:
        ov = {"status": "not_applicable", "message": "The simulated vehicle never uses the owner's local file.",
              "example": False}
    else:
        overlay = overlay if overlay is not None else load_overlay(profile=str(vehicle.get("profile")))
        ov = {k: overlay[k] for k in ("status", "message", "example")}
        if overlay["status"] == "loaded":
            d, ex = overlay["data"], overlay["example"]
            source = EXAMPLE_SOURCE if ex else LOCAL_SOURCE
            for key, label in (("engine", "Engine (owner's label)"), ("transmission_code", "Transmission code")):
                if d.get(key):
                    add(_field(f"owner:{key}", label, d[key], "OWNER-REPORTED", source, example=ex))
            b = d["battery"]
            for key, label in (("model", "Battery model"), ("rated_cca", "Battery rated CCA"),
                               ("installed_date", "Battery installed"), ("health", "Battery health")):
                add(_field(f"owner:battery_{key}", label, b[key] if b[key] is not None else "unknown",
                           "OWNER-REPORTED", source, example=ex))
            if d["odometer"]["km"] is not None:
                add(_field("owner:odometer", "Odometer (owner's file)", d["odometer"], "OWNER-REPORTED", source, example=ex))
            for i, e in enumerate(d["incident_log"]):
                add(_field(f"owner:incident:{i}", "Earlier incident", e, "OWNER-REPORTED", source, example=ex))
            for i, t in enumerate(d["owner_notes"] + d["notes"]):
                add(_field(f"owner:note:{i}", "Owner note", t, "OWNER-REPORTED", source, example=ex))
    label = ("SYNTHETIC: public profile only. This is not a real vehicle." if synthetic else
             "Public profile, live measurements and the owner's local file, each field labelled by evidence.")
    if not synthetic and ov.get("example"):
        label += " The local file is an EXAMPLE with placeholder values."
    return {"vehicle_id": vehicle["id"], "synthetic": synthetic, "label": label,
            "verified_on_vehicle": measured and any(f["evidence"] == "MEASURED" for f in fields),
            "verified_note": "Becomes true only when a real session measured something. Simulation never sets it.",
            "overlay": ov, "evidence_classes": list(EVIDENCE_CLASSES), "fields": fields}


def owner_battery(overlay: dict) -> dict | None:
    """Owner-reported battery facts for the investigation context, labelled. None when there is no usable file."""
    if overlay.get("status") != "loaded":
        return None
    return {"label": "OWNER-REPORTED (unverified, from a local owner file" + ("; EXAMPLE placeholder values" if overlay["example"] else "") + ")",
            "evidence": "OWNER-REPORTED", "example": overlay["example"], "battery": overlay["data"]["battery"]}
