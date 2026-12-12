"""Engine identification for the 2004 Ranger. Suggestions only: the owner confirms in Settings."""
from __future__ import annotations

import re

from .protocol.obd import mask_vin

# VIN position 8, from docs/research/VEHICLE-COMPATIBILITY.md
VIN8 = {"E": ("4.0L", "4.0L SOHC V6"), "U": ("3.0L", "3.0L V6"), "V": ("3.0L", "3.0L V6 flex-fuel"),
        "D": ("2.3L", "2.3L four-cylinder")}


def suggest_engine(vin: str | None, o2_layout: str | None) -> dict | None:
    if vin and vin[7] in VIN8:
        engine, name = VIN8[vin[7]]
        return {"engine": engine, "name": name, "basis": f"VIN position 8 is {vin[7]}", "confidence": "high"}
    if o2_layout in ("33", "13"):
        engine, name = VIN8["E" if o2_layout == "33" else "U"]
        return {"engine": engine, "name": name, "confidence": "low",
                "basis": f"PID $13 sensor layout {o2_layout.upper()} (inferred, not confirmed on a truck)"}
    return None


def identify(vin: str) -> dict:
    """Decode what matters from a typed VIN. The VIN itself is neither stored nor logged."""
    vin = vin.strip().upper()
    if not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", vin):
        raise ValueError("a VIN has 17 letters and digits, without I, O or Q")
    return {"vin_masked": mask_vin(vin), "model_year_2004": vin[9] == "4", "is_ford_truck": vin.startswith("1FT"),
            "suggestion": suggest_engine(vin, None)}
