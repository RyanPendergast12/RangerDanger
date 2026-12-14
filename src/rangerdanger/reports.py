"""Diagnostic reports as JSON, Markdown or self-contained printable HTML."""
from __future__ import annotations

import json
import re
from html import escape

from . import __version__, wizard
from .queries import Queries
from .store import now_iso

DISCLAIMER = ("Observations are measured values. Hypotheses are ranked possibilities, not a diagnosis. Have a qualified "
              "technician confirm the cause before buying parts or relying on the vehicle.")
SYNTHETIC = "SYNTHETIC DATA: produced by the RangerDanger simulator. It does not describe a real vehicle."


def _extras(q: Queries, v: dict, vehicle_id: str, investigation: str | None, session: str | None,
            include_private: bool) -> list[tuple[str, str, object]]:
    """Provenance sections added to every report: what is real, covered, missing and external."""
    g = q.grounding(vehicle_id)
    steps = {s["id"]: s for s in wizard.build(q, [], False, vehicle_id)["steps"]}
    out: list[tuple[str, str, object]] = [
        ("Data origin", "text", ("SYNTHETIC: simulator data, not a truck." if v["synthetic"] else
                                 "Real vehicle record, recorded through an adapter. Nothing here has been verified "
                                 "on a real truck by this project.")
         + " Owner-reported facts are not measurements. External logger recordings are a separate source.")]
    cov = g["signals"]
    scope = f"latest session {g['session']}" if g["session"] else "no session yet"
    out.append((f"Telemetry coverage ({scope})", "table", [["State", "Count", "Signals"]] + [
        [k, len(cov[k]), ", ".join(cov[k][:20])] for k in ("valid", "stale", "no_data", "unsupported", "unknown_support")]
        + [["note", "", "stale, no_data and unsupported are three different things, and none of them means healthy"]]))
    ad = (steps.get("adapter") or {}).get("evidence") or {}
    fw = ad.get("firmware") or {}
    out.append(("Adapter", "table", [["Field", "Value"],
                                     ["Identity", ad.get("profile_id") or "not identified yet"],
                                     ["Identity confidence", ad.get("identity_confidence") or "unknown"],
                                     ["Firmware", fw.get("version") if fw.get("determinable") else "not readable"],
                                     ["Firmware note", fw.get("note") or ""],
                                     ["Adapter quirks logged", ", ".join(sorted({str(x["quirk"]) for x in g["adapter_quirks"]})) or "none"]]))
    scope_imports = q._import_labels(session) if session else g["logger_imports"]
    out.append(("External logger recordings (separate source, never used by rules)", "table",
                [["Id", "Session", "File", "Device", "Alignment", "Origin", "Warnings"]] + [
                    [i["id"], i["session"], i["file_name"], i["device"], "aligned" if i["aligned"] else "NOT ALIGNED",
                     "SYNTHETIC" if i["synthetic"] else "real", "; ".join(i["warnings"])] for i in scope_imports]))
    fuel = q.fuel(vehicle_id)
    if fuel["summary"]["fills"]:
        s = fuel["summary"]
        out.append(("Fuel log (hand-logged; expenditure is not economy)", "table", [["Field", "Value"],
                    ["Fill-ups", s["fills"]], ["Distance (km)", s["distance_km"]], ["Fuel (l)", s["fuel_l"]],
                    ["Litres per 100 km", s["l_per_100km"]], ["Spend split", fuel["decomposition"]["status"]],
                    ["Data gaps", "; ".join(fuel["data_gaps"]) or "none"], ["Caution", fuel["caution"]]]))
    if not session:
        if investigation:
            cat = q.investigation(investigation).get("category")
            topic = {"electrical": "electrical", "fuel_expenditure": "fuel"}.get(cat)
        else:
            topic = "electrical" if not v["synthetic"] or q.sessions(vehicle_id, 1) else None
        if topic:
            gc = q.guided_check(vehicle_id, topic)
            out += [(f"Missing evidence ({topic} guided check)", "list", gc["missing_evidence"]),
                    (f"Suggested next checks ({topic}; parked or manual, in order)", "list",
                     [f"{c['order']}. {c['kind']}: {c['text']}" for c in gc["next_checks"]])]
    if include_private:
        owner = q.owner_context(vehicle_id)
        out.append(("Owner-reported context (OWNER-REPORTED, unverified, private)", "text",
                    json.dumps(owner) if owner else "No owner file."))
    return out


def build(q: Queries, *, vehicle_id: str, investigation: str | None = None, session: str | None = None,
          include_private: bool = False) -> dict:
    """A report is a title plus sections; each section is (heading, kind, content).

    The owner's local overlay is left out unless include_private is true; it is then labelled OWNER-REPORTED."""
    v = q.vehicle(vehicle_id)
    sec: list[tuple[str, str, object]] = []
    title = f"Vehicle report: {v['name']}"
    sec.append(("Vehicle", "table", [["Field", "Value"], ["Name", v["name"]], ["Engine", v["engine"]],
                                     ["VIN", v["vin_masked"] or "not read"],
                                     ["Odometer", f"{v['odometer_km']:.0f} km" if v["odometer_km"] else "not entered"]]))
    if investigation:
        inv = q.investigation(investigation)
        if inv["vehicle_id"] != vehicle_id:
            raise KeyError(f"{investigation} belongs to another vehicle")
        title = f"Investigation {inv['id']}: {inv['title']}"
        res = inv.get("resolution")
        sec += [
            ("Status", "table", [["Field", "Value"], ["Status", inv["status"]], ["Severity", inv["severity"]],
                                 ["Detection confidence", f"{inv['confidence']:.0%}"],
                                 ["Sessions affected", ", ".join(inv["sessions"])],
                                 ["Occurrences", inv["occurrences"]],
                                 ["Clean sessions since", inv["clean_sessions_since"]]]),
            ("Confirmed resolution", "text", "None recorded. No cause has been confirmed." if not res else
             f"Confirmed cause: {res['confirmed_cause']}. Repair: {res.get('repair') or 'not recorded'}. "
             f"Outcome: {res.get('outcome') or 'not recorded'}."),
            ("Observations", "table", [["Evidence", "Session", "Time (s)", "Stance", "Observation"]] + [
                [e["id"], e["session"], "" if e["t0"] is None else f"{e['t0']:.0f}-{e['t1']:.0f}", e["stance"],
                 e["statement"]] for e in inv["evidence"]]),
            ("Hypotheses", "table", [["Rank score", "Hypothesis", "For", "Against"]] + [
                [f"{h['score']:.2f}", h["title"],
                 "; ".join(f"{c['because']} [{', '.join(c['evidence'])}]" for c in h["supporting"]) or "none",
                 "; ".join(f"{c['because']} [{', '.join(c['evidence'])}]" for c in h["contradicting"]) or "none"]
                for h in inv.get("hypotheses", [])]),
            ("How to read the scores", "text", inv.get("ranking_note", "")),
            ("Related trouble codes", "list", inv.get("related_codes", [])),
            ("Recommended checks", "list", inv.get("next_steps", [])),
            ("Safety", "list", inv.get("safety", [])),
            ("Missing evidence", "list", inv.get("missing_evidence", []) + inv.get("cannot_show", [])),
            ("Timeline", "table", [["When", "What"]] + [[x["at"], x["text"]] for x in inv["timeline"]]),
        ]
    elif session:
        s = q.session(session)
        if s["vehicle_id"] != vehicle_id:
            raise KeyError(f"{session} belongs to another vehicle")
        title = f"Session report: {session}"
        sm = s["summary"] or {}
        sec += [
            ("Session", "table", [["Field", "Value"], ["Started", s["started_at"]], ["Source", s["source"]],
                                  ["Duration", f"{sm.get('duration_s', 0):.0f} s"],
                                  ["Ended because", sm.get("end_reason", "still running")],
                                  ["Communication errors", sm.get("comm_errors", 0)]]),
            ("Trouble codes", "list", sm.get("codes", [])),
            ("Findings", "table", [["Id", "Rule", "Severity", "Confidence", "Finding"]] + [
                [d["id"], d["rule_id"], d["severity"], f"{d['confidence']:.0%}", d["title"]] for d in s["findings"]]),
            ("Measurements", "table", [["Signal", "Min", "Mean", "Max", "Samples"]] + [
                [k, x["min"], x["mean"], x["max"], x["n"]] for k, x in sm.get("signals", {}).items()]),
        ]
    else:
        codes, ready = q.codes(vehicle_id), q.readiness(vehicle_id)
        sec += [
            ("Trouble codes", "table", [["Code", "State", "Description"]] + [
                [c["code"], st, c["title"]] for st in ("stored", "pending") for c in codes[st]]
             if codes["read"] else [["Codes have never been read"]]),
            ("Readiness monitors", "table", [["Monitor", "State"]] + [[k, x] for k, x in ready["monitors"].items()]),
            ("Open investigations", "table", [["Id", "Title", "Severity", "Leading hypothesis"]] + [
                [i["id"], i["title"], i["severity"], i["top_hypothesis"] or ""]
                for i in q.investigations(vehicle_id) if i["status"] in ("open", "monitoring")]),
            ("Recurring findings", "table", [["Rule", "Finding", "Sessions", "Notes"]] + [
                [g["rule"], g["title"], len(g["hits"]), "; ".join(g["notes"])]
                for g in q.ghosts(vehicle_id)["ghosts"] if g["recurring"]]),
            ("Maintenance", "table", [["Date", "Item", "Notes"]] + [
                [m["date"], m["title"], m["notes"] or ""] for m in q.maintenance(vehicle_id)["records"]]),
        ]
    sec += _extras(q, v, vehicle_id, investigation, session, include_private)
    return {"title": title, "generated_at": now_iso(), "version": __version__, "synthetic": v["synthetic"],
            "disclaimer": DISCLAIMER, "sections": [{"heading": h, "kind": k, "content": c} for h, k, c in sec]}


def markdown(r: dict) -> str:
    def cell(x) -> str:
        """Plain text only: user notes must not become HTML, links or remote images."""
        return re.sub(r"([\\|\[\]])", r"\\\1", " ".join(str(x).split())).replace("&", "&amp;").replace("<", "&lt;")
    out = [f"# {cell(r['title'])}", "", f"Generated {r['generated_at']} by RangerDanger {r['version']}", ""]
    if r["synthetic"]:
        out += [f"> **{SYNTHETIC}**", ""]
    out += [f"> {r['disclaimer']}", ""]
    for s in r["sections"]:
        out += [f"## {s['heading']}", ""]
        c = s["content"]
        if s["kind"] == "text":
            out.append(cell(c))
        elif s["kind"] == "list":
            out += [f"- {cell(x)}" for x in c] or ["None."]
        elif len(c) < 2:
            out.append("None." if len(c[0]) > 1 else cell(c[0][0]))
        else:
            out += ["| " + " | ".join(map(cell, row)) + " |" for row in c]
            out.insert(len(out) - len(c) + 1, "|" + "---|" * len(c[0]))
        out.append("")
    return "\n".join(out)


_CSS = """body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1b1e22}
h1{font-size:1.6rem}h2{font-size:1.1rem;margin-top:2rem;border-bottom:1px solid #c9ced4}
table{border-collapse:collapse;width:100%}th,td{text-align:left;vertical-align:top;padding:.35rem .5rem;
border-bottom:1px solid #e3e6e9}.syn{background:#fff3cd;border:2px solid #b7791f;padding:.6rem}
.note{color:#4a5158}"""


def html(r: dict) -> str:
    e = escape
    out = [f"<!doctype html><html lang=en><meta charset=utf-8><title>{e(r['title'])}</title><style>{_CSS}</style>",
           f"<h1>{e(r['title'])}</h1><p class=note>Generated {e(r['generated_at'])} by RangerDanger {r['version']}</p>"]
    if r["synthetic"]:
        out.append(f"<p class=syn><strong>{SYNTHETIC}</strong></p>")
    out.append(f"<p class=note>{e(r['disclaimer'])}</p>")
    for s in r["sections"]:
        out.append(f"<h2>{e(s['heading'])}</h2>")
        c = s["content"]
        if s["kind"] == "text":
            out.append(f"<p>{e(c)}</p>")
        elif s["kind"] == "list":
            out.append("<ul>" + "".join(f"<li>{e(str(x))}</li>" for x in c) + "</ul>" if c else "<p>None.</p>")
        elif len(c) < 2:
            out.append("<p>None.</p>" if len(c[0]) > 1 else f"<p>{e(str(c[0][0]))}</p>")
        else:
            head, *rows = c
            out.append("<table><tr>" + "".join(f"<th>{e(str(x))}</th>" for x in head) + "</tr>" + "".join(
                "<tr>" + "".join(f"<td>{e(str(x))}</td>" for x in row) + "</tr>" for row in rows) + "</table>")
    return "".join(out) + "</html>"
