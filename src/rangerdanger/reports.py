"""Diagnostic reports as JSON, Markdown or self-contained printable HTML."""
from __future__ import annotations

import re
from html import escape

from . import __version__
from .queries import Queries
from .store import now_iso

DISCLAIMER = ("Observations are measured values. Hypotheses are ranked possibilities, not a diagnosis. Have a qualified "
              "technician confirm the cause before buying parts or relying on the vehicle.")
SYNTHETIC = "SYNTHETIC DATA: produced by the RangerDanger simulator. It does not describe a real vehicle."


def build(q: Queries, *, vehicle_id: str, investigation: str | None = None, session: str | None = None) -> dict:
    """A report is a title plus sections; each section is (heading, kind, content)."""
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
