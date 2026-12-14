"""Fill-up records and fuel arithmetic. Local record keeping only: nothing here reads the vehicle.

Stored units: litres, kilometres, a plain cost number (shown as USD). No card, station or location data.
Economy is never measured automatically. It comes only from fill-ups the owner logged.
"""
from __future__ import annotations

import datetime as dt
import math
import re

from .logger_import import _clean
from .store import Store, now_iso, public_id

KM_PER_MILE = 1.609344
L_PER_GAL = 3.785411784  # US gallon
MPG_MIN, MPG_MAX = 2.0, 60.0  # outside this a typo is more likely than a truck: kept, but flagged suspect
MAX_VOLUME_L = 150.0
MIN_DATE = dt.date(1990, 1, 1)
NOTE_CAP, GRADE_CAP = 200, 30
MOVE = 0.05  # a factor that moved less than 5 % is treated as unchanged
CANNOT_TELL = [
    "Spending alone is not a fault diagnosis. A higher bill can come from more driving or a higher price.",
    "A change in fuel economy needs distance-matched data: full-tank fill-ups with a continuous odometer.",
    "Fill-ups cannot show why economy changed. No OBD fuel-rate reading is used and nothing here measures it.",
    "A fuel leak or a smell of fuel is a safety issue. Stop and have it inspected; do not wait for a chart.",
]


def economy(distance_km: float, fuel_l: float) -> dict | None:
    """Both units from the same unrounded numbers."""
    if not (distance_km > 0 and fuel_l > 0):
        return None
    return {"l_per_100km": fuel_l / distance_km * 100, "mpg_us": (distance_km / KM_PER_MILE) / (fuel_l / L_PER_GAL)}


def _sorted(fills: list[dict]) -> list[dict]:
    return sorted(fills, key=lambda f: (f["date"], f["odometer_km"], f.get("n", 0)))


def intervals(fills: list[dict]) -> list[dict]:
    """Full-tank method. One entry per full fill; partial fills add their litres to the next full fill.

    A `missed_before` flag, a first full fill or an odometer that does not increase gives no value, with the reason.
    """
    out, anchor, vol, cost, cost_ok = [], None, 0.0, 0.0, True
    for f in _sorted(fills):
        broke = bool(f.get("missed_before"))
        if broke:
            anchor = None
        if anchor is not None:
            vol += f["volume_l"]
            if f.get("total_cost") is None:
                cost_ok = False
            else:
                cost += f["total_cost"]
        if not f["full_tank"]:
            continue
        entry = {"fill_id": f["id"], "from_fill_id": anchor["id"] if anchor else None, "status": "none",
                 "reason": None, "distance_km": None, "fuel_l": None, "days": None, "l_per_100km": None,
                 "mpg_us": None, "cost": None, "cost_per_km": None, "cost_per_day": None,
                 "suspect": False, "suspect_reason": None}
        if anchor is None:
            entry["reason"] = ("an earlier fill-up was not logged, so the chain restarts here" if broke
                               else "first full fill: nothing to compare with yet")
        else:
            dist = f["odometer_km"] - anchor["odometer_km"]
            if dist <= 0:
                entry["reason"] = "the odometer does not increase between the two full fills"
            else:
                eco = economy(dist, vol)
                if eco is None:
                    entry["reason"] = "no fuel volume recorded in the interval"
                else:
                    days = (dt.date.fromisoformat(f["date"]) - dt.date.fromisoformat(anchor["date"])).days
                    entry |= {"status": "ok", "distance_km": dist, "fuel_l": vol, "days": days,
                              "l_per_100km": round(eco["l_per_100km"], 3), "mpg_us": round(eco["mpg_us"], 3)}
                    if cost_ok:
                        entry |= {"cost": round(cost, 2), "cost_per_km": cost / dist,
                                  "cost_per_day": cost / days if days > 0 else None}
                    if eco["mpg_us"] < MPG_MIN or eco["mpg_us"] > MPG_MAX:
                        entry["suspect"] = True
                        entry["suspect_reason"] = (f"{eco['mpg_us']:.1f} US mpg is outside {MPG_MIN:g} to {MPG_MAX:g}: "
                                                   "check the odometer and litres for a typo or a missed fill-up")
        out.append(entry)
        anchor, vol, cost, cost_ok = f, 0.0, 0.0, True
    return out


def _prev_month(m: str) -> str:
    y, mo = int(m[:4]), int(m[5:])
    return f"{y - 1}-12" if mo == 1 else f"{y}-{mo - 1:02d}"


def monthly(fills: list[dict], suspect_ids: set[str] = frozenset()) -> list[dict]:
    """Calendar-month table. Distance runs from the last fill of the previous month to the last fill of this one,
    so it is only given when both are full tanks and the previous month has fill-ups (continuous coverage)."""
    by: dict[str, list[dict]] = {}
    for f in _sorted(fills):
        by.setdefault(f["date"][:7], []).append(f)
    out = []
    for m in sorted(by):
        g, prev = by[m], by.get(_prev_month(m))
        vol = sum(f["volume_l"] for f in g)
        spend = sum(f["total_cost"] for f in g) if all(f.get("total_cost") is not None for f in g) else None
        priced = [f for f in g if f.get("total_cost") is not None]
        pv = sum(f["volume_l"] for f in priced)
        reasons = []
        if any(f.get("missed_before") for f in g):
            reasons.append("a fill-up before one of these was not logged")
        if len(g) < 2:
            reasons.append("fewer than 2 fill-ups")
        dist, why = None, None
        if any(f.get("missed_before") for f in g):
            why = "a fill-up was not logged this month"
        elif not prev:
            why = f"no fill-ups in {_prev_month(m)}, so the distance since then is unknown"
        elif not (g[-1]["full_tank"] and prev[-1]["full_tank"]):
            why = "the last fill-up of this month or the month before was not a full tank"
        elif g[-1]["odometer_km"] - prev[-1]["odometer_km"] <= 0:
            why = "the odometer does not increase"
        else:
            dist = g[-1]["odometer_km"] - prev[-1]["odometer_km"]
        eco = economy(dist, vol) if dist else None
        out.append({"month": m, "fills": len(g), "volume_l": vol, "spend": spend,
                    "avg_price_per_l": sum(f["total_cost"] for f in priced) / pv if priced and pv > 0 else None,
                    "distance_km": dist, "distance_note": why,
                    "l_per_100km": round(eco["l_per_100km"], 3) if eco else None,
                    "mpg_us": round(eco["mpg_us"], 3) if eco else None,
                    "incomplete": bool(reasons), "incomplete_reasons": reasons,
                    "suspect_fills": sum(f["id"] in suspect_ids for f in g)})
    return out


def _pos(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def _logmean(x: float, y: float) -> float:
    return x if x == y else (x - y) / (math.log(x) - math.log(y))


def decompose(a: dict, b: dict, labels: tuple[str, str] = ("A", "B"), suspect: bool = False) -> dict:
    """Split the spend change A to B into distance, price and economy (LMDI, exactly additive).

    spend = distance_km x price_per_l x l_per_km. Each period needs distance_km, litres and spend, all above zero.
    If anything is missing the factors are `unknown` and nothing is attributed.
    """
    missing = [f"{lab}: {what}" for lab, p in zip(labels, (a, b), strict=True)
               for key, what in (("distance_km", "distance (needs a continuous odometer record)"),
                                 ("litres", "litres bought"), ("spend", "the cost of every fill-up"))
               if not _pos(p.get(key))]
    out = {"periods": {labels[0]: dict(a), labels[1]: dict(b)}, "what_this_cannot_tell_you": list(CANNOT_TELL)}
    if missing:
        unk = {k: "unknown" for k in ("distance", "price", "economy")}
        return out | {"status": "unknown", "spend_change": None, "factors": unk, "dominant": None,
                      "missing": missing, "explanations": _explain(None, suspect)}
    f = {}
    for k, p in (("a", a), ("b", b)):
        f[k] = {"distance": p["distance_km"], "price": p["spend"] / p["litres"], "economy": p["litres"] / p["distance_km"]}
    total = b["spend"] - a["spend"]
    lm = _logmean(b["spend"], a["spend"])
    factors = {}
    for k in ("distance", "price", "economy"):
        ratio = f["b"][k] / f["a"][k]
        amount = lm * math.log(ratio)
        factors[k] = {"before": f["a"][k], "after": f["b"][k], "ratio": ratio, "contribution": amount,
                      "share": amount / total if total else None}
    big = max(factors, key=lambda k: abs(factors[k]["contribution"]))
    dom = big if total and abs(factors[big]["contribution"]) >= 0.5 * abs(total) else None
    return out | {"status": "ok", "spend_change": total, "spend_ratio": b["spend"] / a["spend"], "factors": factors,
                  "dominant": dom, "mixed": dom is None and bool(total), "missing": [],
                  "explanations": _explain(factors if total else None, suspect)}


def _explain(factors: dict | None, suspect: bool) -> list[dict]:
    def row(cause: str, evidence: str, detail: str) -> dict:
        return {"cause": cause, "evidence": evidence, "detail": detail}

    def judge(k: str, cause: str, words: str) -> dict:
        if factors is None:
            return row(cause, "none yet", "not enough data to attribute the change")
        x = factors[k]
        pct = (x["ratio"] - 1) * 100
        if abs(x["ratio"] - 1) < MOVE:
            return row(cause, "contradicted by data", f"{words} changed {pct:+.1f} %, which is about the same")
        share = x["share"]
        if share is not None and share >= 0.25:
            return row(cause, "supported by data", f"{words} changed {pct:+.0f} %: contributes {x['contribution']:+.2f} "
                       f"of the {sum(v['contribution'] for v in factors.values()):+.2f} change")
        return row(cause, "none yet", f"{words} changed {pct:+.0f} % but moves spend little or the other way")

    return [judge("distance", "More driving", "distance"),
            judge("price", "Higher fuel price", "price per litre"),
            judge("economy", "Worse fuel economy (litres per km)", "litres per km"),
            row("A mechanical cause of worse economy", "none yet",
                "These numbers cannot say why economy changed. Check tyre pressure, short or cold trips, load and "
                "towing, and have a mechanic look if economy stays worse on matched trips"),
            row("A logging mistake (typo or missed fill-up)", "supported by data" if suspect else "none yet",
                "a fill-up in these months is flagged suspect" if suspect else
                "no fill-up in these months is flagged suspect, which does not prove the log is right"),
            row("A fuel leak", "none yet", "Fill-ups cannot show a leak. A smell of fuel or drips is a safety issue: "
                "stop and have it inspected")]


def spend_arithmetic(spend_before: float, spend_after: float, price_per_l: float,
                     l_per_100km: float | None = None) -> dict:
    """What a spend rise implies in litres at a given price. Pure arithmetic: it says nothing about any truck."""
    if not (_pos(spend_before) and _pos(spend_after) and _pos(price_per_l)):
        return {"ratio": None, "litres_before": None, "litres_after": None, "extra_litres": None,
                "km_before": None, "km_after": None}
    lb, la = spend_before / price_per_l, spend_after / price_per_l
    km = (lambda lit: lit / l_per_100km * 100) if _pos(l_per_100km) else (lambda _lit: None)
    return {"ratio": spend_after / spend_before, "litres_before": lb, "litres_after": la, "extra_litres": la - lb,
            "km_before": km(lb), "km_after": km(la)}


# -- validation and storage

def check_new(existing: list[dict], new: dict, today: dt.date) -> None:
    """Raise ValueError with a clear reason. `existing` rows need date and odometer_km."""
    d = dt.date.fromisoformat(new["date"])
    if d < MIN_DATE:
        raise ValueError("the date is before 1990")
    if d > today + dt.timedelta(days=1):
        raise ValueError("the date is in the future")
    if not (0 < new["volume_l"] <= MAX_VOLUME_L):
        raise ValueError(f"volume must be above 0 and at most {MAX_VOLUME_L:g} litres")
    if new.get("total_cost") is not None and not new["total_cost"] > 0:
        raise ValueError("total_cost must be above 0, or left empty if unknown")
    if not 0 <= new["odometer_km"] <= 3e6:
        raise ValueError("the odometer must be between 0 and 3,000,000 km")
    for e in existing:
        if e["date"] < new["date"] and new["odometer_km"] < e["odometer_km"]:
            raise ValueError(f"the odometer is lower than {e['odometer_km']:g} km logged on the earlier date {e['date']}")
        if e["date"] > new["date"] and new["odometer_km"] > e["odometer_km"]:
            raise ValueError(f"the odometer is higher than {e['odometer_km']:g} km already logged on the later date {e['date']}")
        if e["date"] != new["date"] and new["odometer_km"] == e["odometer_km"]:
            raise ValueError(f"the odometer equals the {e['date']} entry but the date differs: a fill-up uses fuel "
                             "only after driving. Same-day entries may share an odometer reading")


def record_fillup(store: Store, vehicle_id: str, *, date: str, odometer_km: float, volume_l: float,
                  total_cost: float | None = None, full_tank: bool = True, missed_before: bool = False,
                  fuel_grade: str | None = None, note: str | None = None, today: dt.date | None = None) -> int:
    """Validate and store one fill-up. `synthetic` is copied from the vehicle, never chosen by the caller."""
    new = {"date": date, "odometer_km": odometer_km, "volume_l": volume_l, "total_cost": total_cost}
    with store.transaction() as db:
        v = db.execute("SELECT synthetic FROM vehicles WHERE id=?", (vehicle_id,)).fetchone()
        if v is None:
            raise KeyError(f"no vehicle {vehicle_id}")
        check_new([dict(r) for r in db.execute("SELECT date, odometer_km FROM fillups WHERE vehicle_id=?",
                                               (vehicle_id,))], new, today or dt.date.today())
        cur = db.execute(
            "INSERT INTO fillups(vehicle_id,date,odometer_km,volume_l,total_cost,full_tank,missed_before,fuel_grade,"
            "note,synthetic,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (vehicle_id, date, odometer_km, volume_l, total_cost, int(full_tank), int(missed_before),
             _clean(fuel_grade, GRADE_CAP) if fuel_grade else None, _clean(note, NOTE_CAP) if note else None,
             int(v["synthetic"]), now_iso()))
        db.execute("UPDATE vehicles SET odometer_km=? WHERE id=? AND (odometer_km IS NULL OR odometer_km<?)",
                   (odometer_km, vehicle_id, odometer_km))
        return int(cur.lastrowid)


def load_fills(store: Store, vehicle_id: str) -> list[dict]:
    out = []
    for r in store.rows("SELECT * FROM fillups WHERE vehicle_id=? ORDER BY date, odometer_km, n", vehicle_id):
        out.append(r | {"id": public_id("fillups", r["n"]), "full_tank": bool(r["full_tank"]),
                        "missed_before": bool(r["missed_before"]), "synthetic": bool(r["synthetic"])})
    return out


def report(fills: list[dict], synthetic: bool, a: str | None = None, b: str | None = None,
           today: dt.date | None = None, units: str = "metric") -> dict:
    """Everything the fuel page shows. Pure: takes rows from load_fills."""
    today = today or dt.date.today()
    for key in (a, b):
        if key is not None and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", key):
            raise ValueError("a and b must be months written YYYY-MM")
    if (a is None) != (b is None):
        raise ValueError("give both a and b, or neither")
    ivs = intervals(fills)
    by_fill = {i["fill_id"]: i for i in ivs}
    suspects = {i["fill_id"] for i in ivs if i["suspect"]}
    months = monthly(fills, suspects)
    by_month = {m["month"]: m for m in months}
    gaps = []
    if not fills:
        gaps.append("No fill-ups logged yet.")
    if sum(f["full_tank"] for f in fills) < 2 and fills:
        gaps.append("Fuel economy needs at least two full-tank fill-ups.")
    if n := sum(f["total_cost"] is None for f in fills):
        gaps.append(f"{n} fill-up(s) have no cost, so spend and price are unknown for those months.")
    if n := sum(f["missed_before"] for f in fills):
        gaps.append(f"{n} fill-up(s) are marked as following an unlogged fill-up; economy restarts after each.")
    if n := len(suspects):
        gaps.append(f"{n} interval(s) look implausible and are flagged suspect; they are left out of the averages.")
    cur = today.strftime("%Y-%m")

    def period(m: dict | None) -> dict:
        if m is None:
            return {"month": None, "distance_km": None, "litres": None, "spend": None}
        return {"month": m["month"], "distance_km": m["distance_km"], "litres": m["volume_l"], "spend": m["spend"]}

    if a is None:
        usable = [m for m in months if m["month"] != cur and m["distance_km"] and m["spend"] and not m["incomplete"]]
        usable = usable if len(usable) >= 2 else [m for m in months if m["month"] != cur and m["distance_km"]
                                                  and m["spend"] and not any("not logged" in r for r in m["incomplete_reasons"])]
        pa, pb = (period(usable[-2]), period(usable[-1])) if len(usable) >= 2 else (None, None)
        if pa is None:
            gaps.append("Fewer than two finished months have a continuous odometer record and a cost for every "
                        "fill-up, so spend cannot be split yet.")
            pa = pb = period(None)
    else:
        pa, pb = period(by_month.get(a)), period(by_month.get(b))
        pa["month"], pb["month"] = pa["month"] or a, pb["month"] or b
        for key, p in ((a, pa), (b, pb)):
            if key not in by_month:
                gaps.append(f"No fill-ups in {key}.")
    dec = decompose(pa, pb, ("A", "B"), suspect=any(by_month.get(p["month"], {}).get("suspect_fills") for p in (pa, pb)))
    ok = [i for i in ivs if i["status"] == "ok" and not i["suspect"]]
    dist, fuel = sum(i["distance_km"] for i in ok), sum(i["fuel_l"] for i in ok)
    eco = economy(dist, fuel)
    shown = [f | {"price_per_l": f["total_cost"] / f["volume_l"] if f["total_cost"] is not None else None,
                  "economy": by_fill.get(f["id"])} for f in fills]
    for f in shown:
        f.pop("n", None)
        f.pop("vehicle_id", None)
    return {"synthetic": synthetic, "units": {"setting": units, "stored": "kilometres and litres",
                                              "currency": "USD (assumed, not stored)"},
            "fills": shown, "intervals": ivs, "months": months,
            "summary": {"fills": len(fills), "full_fills": sum(f["full_tank"] for f in fills),
                        "intervals_with_value": len(ok), "suspect_intervals": len(suspects),
                        "distance_km": dist or None, "fuel_l": fuel or None,
                        "l_per_100km": round(eco["l_per_100km"], 3) if eco else None,
                        "mpg_us": round(eco["mpg_us"], 3) if eco else None,
                        "last_fill_date": fills[-1]["date"] if fills else None},
            "decomposition": dec, "data_gaps": gaps,
            "caution": "Logged by hand. Economy is computed from fill-ups, not measured by the vehicle."}
