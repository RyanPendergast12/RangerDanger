"""Adapter profiles: what we expect from each adapter family, and an identity verdict from what it printed.

Everything here is data plus one function. Every banner pattern comes from docs/research/VGATE-VLINKER-FS-USB.md or the
ELM327/STN data sheets and is UNVERIFIED against a real device (`verified_on_device` is False everywhere). All text
that came from the adapter or from the USB descriptors is untrusted: it is cleaned and capped before it is stored.
"""
from __future__ import annotations

import re

# Firmware needed for pre-2006 vehicles: 2.2.78 added receive filtering for J1850 PWM (Vgate changelog, read in research).
VGATE_MIN_FIRMWARE = "2.2.78"
VGATE_CURRENT_FIRMWARE = "2.3.04"
FTDI_VID = "0403"
SIMULATOR_ID = "simulator"

GENUINE_NOTE = ("RangerDanger cannot prove in software that an adapter is genuine. A matching banner shows what the "
                "adapter prints, which a copy can print as well. The only checks are Vgate's own tools and a bench test.")

PROFILES: dict[str, dict] = {
    "vgate_vlinker_fs_usb": {
        "name": "Vgate vLinker FS USB",
        "verified_on_device": False,
        # ATI prints "ELM327 v2.3" on firmware 2.3.02 or newer (Vgate changelog); other text is a guess.
        "banner": {"any": r"(?i)vlinker|vgate", "ati": r"(?i)ELM327\s+v2\.3\b", "sti_unsupported": r"^\?$"},
        "usb_vid": FTDI_VID,  # a hint only; the PID is unverified and a VID never identifies an adapter by itself
        "baud_candidates": (115200,),
        "supports_stn": False,  # "?" to ST* commands is expected and is not an error
        "voltage_command": "ATRV",
        "quirks": [
            "The first characters after sleep may be dropped. The echo check catches that and reconnects.",
            "Prints BUFFER SMALL or BUF SMALL instead of BUFFER FULL. Treated as an error, never as data.",
            "Some USB 3.0 ports do not detect it. A USB 2.0 hub or the V2 cable is the usual workaround.",
            "Firmware 2.3.04 also supports a faster J1850 PWM mode (83.3 kbit/s). This truck needs 41.6 kbit/s.",
        ],
        "firmware_notes": f"Pre-2006 vehicles need {VGATE_MIN_FIRMWARE} or newer. Current for the FS USB: "
                          f"{VGATE_CURRENT_FIRMWARE}. ATI shows only 'ELM327 v2.3' on 2.3.02 and newer.",
    },
    "obdlink_ex": {
        "name": "OBDLink EX",
        "verified_on_device": False,
        "banner": {"any": r"(?i)obdlink", "sti": r"(?i)^STN\d+"},
        "usb_vid": FTDI_VID,
        "baud_candidates": (115200,),
        "supports_stn": True,
        "voltage_command": "ATRV",
        "quirks": ["Answers STI with an STN firmware string such as 'STN2230 v5.10.3'."],
        "firmware_notes": "STI prints the STN chip firmware version.",
    },
    "generic_elm327": {
        "name": "Generic ELM327-compatible adapter",
        "verified_on_device": False,
        "banner": {"ati": r"(?i)ELM327\s+v\d"},
        "usb_vid": None,
        "baud_candidates": (115200, 38400, 9600),
        "supports_stn": False,
        "voltage_command": "ATRV",
        "quirks": ["Many copies print an ELM327 v1.5 banner and lack the J1850 PWM wiring this truck needs."],
        "firmware_notes": "The version in the banner is a label and is not the real firmware version.",
    },
    SIMULATOR_ID: {
        "name": "RangerDanger simulator",
        "verified_on_device": False,
        "banner": {"any": r"(?i)rangerdanger"},
        "usb_vid": None,
        "baud_candidates": (115200,),
        "supports_stn": True,
        "voltage_command": "ATRV",
        "quirks": [],
        "firmware_notes": "Not a real adapter.",
    },
}


def clean(text: object, limit: int = 60) -> str:
    """Printable characters only (control and bidi characters are not printable), capped."""
    return "".join(c for c in str(text) if c.isprintable())[:limit]


def _hit(pattern: str | None, text: str) -> bool:
    return bool(pattern and re.search(pattern, text))


def _version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.split("."))


def _firmware(profile_id: str, texts: dict[str, str]) -> dict:
    """Parse a version only from what the allowlisted commands printed. Never guess one."""
    found = None
    for source in ("sti", "at1", "ati"):
        if m := re.search(r"(?<![\d.])v?(\d{1,3}\.\d{1,3}\.\d{1,3})(?![\d.])", texts.get(source) or ""):
            found = (m[1], source.upper().replace("AT1", "AT@1"))
            break
    out: dict = {"version": found[0] if found else None, "read_from": found[1] if found else None,
                 "determinable": bool(found), "minimum_known": None, "meets_minimum": None,
                 "note": "", "check_with": None}
    if profile_id == "vgate_vlinker_fs_usb":
        out["minimum_known"] = VGATE_MIN_FIRMWARE
        if found:
            out["meets_minimum"] = _version_tuple(found[0]) >= _version_tuple(VGATE_MIN_FIRMWARE)
            out["note"] = (f"{found[1]} printed a version, {found[0]}. Whether that is the firmware number is "
                           "unverified on a real adapter.")
        else:
            out["note"] = ("The firmware version number cannot be read with the commands this program is allowed "
                           "to send. ATI shows only a compatibility label such as 'ELM327 v2.3'. "
                           f"This truck needs firmware {VGATE_MIN_FIRMWARE} or newer. Check it with Vgate's own "
                           "updater (see docs/research/VGATE-VLINKER-FS-USB.md, section 4). RangerDanger never flashes.")
            out["check_with"] = "Vgate's vLinkerFwUpdater, on a bench computer"
    elif found:
        out["note"] = f"{found[1]} printed version {found[0]}."
    else:
        out["note"] = "No firmware version was printed."
    return out


def identify_adapter(*, ati: str = "", at1: str | None = None, sti: str | None = None, stdi: str | None = None,
                     usb: dict | None = None) -> dict:
    """Verdict from the printed banners. `usb` is {"vid", "pid"} from the port list; it supports a match, never makes one."""
    texts = {"ati": clean(ati), "at1": clean(at1 or ""), "sti": clean(sti or ""), "stdi": clean(stdi or "")}
    texts = {k: "" if v == "?" else v for k, v in texts.items()}  # "?" is the ELM answer for an unknown command
    blob = " ".join(texts.values())
    vid = clean((usb or {}).get("vid") or "", 4).upper() or None
    pid = clean((usb or {}).get("pid") or "", 4).upper() or None
    ftdi = vid == FTDI_VID
    confirmed: list[str] = []
    cautions: list[str] = []
    pid_ = "unknown"

    def banner_ok(name: str) -> bool:
        return _hit(PROFILES[name]["banner"].get("any"), blob)

    if banner_ok(SIMULATOR_ID):
        pid_ = SIMULATOR_ID
        confirmed.append("the adapter calls itself a RangerDanger simulator")
    elif banner_ok("obdlink_ex") or _hit(PROFILES["obdlink_ex"]["banner"]["sti"], texts["sti"]):
        pid_ = "obdlink_ex"
        confirmed.append("STI/banner text names an OBDLink or STN adapter")
    elif banner_ok("vgate_vlinker_fs_usb"):
        pid_ = "vgate_vlinker_fs_usb"
        confirmed.append("banner text contains vLinker or Vgate")
    elif _hit(PROFILES["vgate_vlinker_fs_usb"]["banner"]["ati"], texts["ati"]) and ftdi:
        pid_ = "vgate_vlinker_fs_usb"
        confirmed.append("ATI printed 'ELM327 v2.3' on an FTDI USB port (USB VID 0403 is a hint only)")
        cautions.append("Other FTDI-based ELM327 copies print the same text. This is a probable match, not proof.")
    elif _hit(PROFILES["generic_elm327"]["banner"]["ati"], texts["ati"]):
        pid_ = "generic_elm327"
        confirmed.append("ATI printed an ELM327 banner")
    prof = PROFILES.get(pid_)
    if pid_ == "unknown":
        cautions.append("The adapter printed nothing we recognise. Treat it as an unknown adapter.")
    if pid_ == "vgate_vlinker_fs_usb":
        if re.search(r"(?i)ELM327\s+v1\.", texts["ati"]):
            cautions.append("ATI printed an ELM327 v1.x banner. Vgate describes v2.3 for this adapter, so this may be a "
                            "copy or very old firmware (inference, unverified).")
        if not ftdi and usb is not None:
            cautions.append("The USB port is not an FTDI device (VID 0403), which is what the vLinker FS USB is expected to be.")
    if pid_ == "generic_elm327":
        cautions.append("A generic ELM327 may lack J1850 PWM. The protocol check decides, not the banner.")
    if pid_ == "obdlink_ex":
        cautions.append("A matching banner does not show the unit is genuine or free of the late-2026 fault the "
                        "buying guide mentions.")
    if pid_ != "unknown" and pid_ != SIMULATOR_ID and (vid or pid):
        confirmed.append(f"USB hint: VID {vid or '?'}, PID {pid or '?'} (never proof by itself)")
    return {
        "profile_id": pid_,
        "profile_name": prof["name"] if prof else "Unknown adapter",
        "identity_confidence": "banner match" if prof else "unknown",
        "confirmed_by": confirmed,
        "banner": texts["ati"], "at1": texts["at1"], "sti": texts["sti"], "stdi": texts["stdi"],
        "usb": {"vid": vid, "pid": pid} if (vid or pid) else None,
        "supports_stn": prof["supports_stn"] if prof else None,
        "baud_candidates": list(prof["baud_candidates"]) if prof else [115200, 38400, 9600],
        "voltage_command": "ATRV",
        "quirks": list(prof["quirks"]) if prof else [],
        "firmware": _firmware(pid_, texts),
        "genuine_clone_note": GENUINE_NOTE,
        "cautions": cautions,
        "unverified": True,  # no profile has been checked against a real device
        "simulated": pid_ == SIMULATOR_ID,
    }
