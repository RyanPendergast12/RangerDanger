"""Turns detections into investigations: evidence for and against, ranked hypotheses, next steps.

Vocabulary is strict. An *observation* is measured. A *hypothesis* is ranked, never proven.
A *confirmed resolution* exists only when the user records one.
"""
from __future__ import annotations

import re
from datetime import datetime

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .. import config
from ..protocol.signals import SIGNALS
from ..store import Store, now_iso, public_id

SEVERITIES = ["info", "low", "medium", "high", "critical"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Stat(_Strict):
    signal: str
    stat: str = Field(pattern="^(min|max|mean|warm_idle)$")
    op: str = Field(pattern="^(>|<)$")
    value: float


class Clue(_Strict):
    """One reason that raises or lowers a hypothesis. Exactly one of rules, dtc, stat, recurs."""
    because: str
    weight: float = Field(gt=0, le=.5)
    rules: list[str] | None = None
    dtc: str | None = None
    stat: Stat | None = None
    recurs: int | None = None  # seen in at least this many sessions


class Hypothesis(_Strict):
    id: str
    title: str
    prior: float = Field(gt=0, lt=1)
    supports: list[Clue] = []
    contradicts: list[Clue] = []
    verify: list[str] = Field(min_length=1)


class Playbook(_Strict):
    category: str
    title: str
    hypotheses: list[Hypothesis] = Field(min_length=1)
    needs_signals: list[str] = []
    cannot_show: list[str] = []
    safety: list[str] = []


def load_playbooks() -> dict[str, Playbook]:
    books = [Playbook.model_validate(yaml.safe_load(p.read_text(encoding="utf-8")))
             for p in sorted(config.PLAYBOOK_DIR.glob("*.yaml"))]
    return {b.category: b for b in books}


class Investigator:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.books = load_playbooks()

    def on_detection(self, det_n: int) -> int | None:
        det = self.store.one("SELECT * FROM detections WHERE n=?", det_n)
        inv = det["investigation"]
        if inv is None:
            open_ = self.store.one(
                "SELECT n FROM investigations WHERE vehicle_id=? AND category=? AND status IN ('open','monitoring') "
                "ORDER BY n DESC LIMIT 1", det["vehicle_id"], det["category"])
            if open_:
                inv = open_["n"]
            elif SEVERITIES.index(det["severity"]) >= 2:
                inv = self.store.insert(
                    "investigations", vehicle_id=det["vehicle_id"], category=det["category"], title=det["title"],
                    rule_id=det["rule_id"], severity=det["severity"], confidence=det["confidence"], status="open",
                    created_at=now_iso(), updated_at=now_iso())
            else:
                return None  # low-severity findings stay as detections until something bigger groups them
            self.store.update("detections", det_n, investigation=inv)
        self.store.run("UPDATE evidence SET investigation=? WHERE detection=? AND investigation IS NULL", inv, det_n)
        self.refresh(inv)
        return inv

    def on_session_end(self, session: int) -> None:
        for r in self.store.rows("SELECT DISTINCT investigation i FROM detections WHERE session=? "
                                 "AND investigation IS NOT NULL", session):
            self.refresh(r["i"])

    # -- analysis
    def refresh(self, inv_n: int) -> dict:
        inv = self.store.one("SELECT * FROM investigations WHERE n=?", inv_n)
        dets = self.store.rows("SELECT * FROM detections WHERE investigation=? ORDER BY n", inv_n)
        if not dets:
            return inv["doc"]
        sessions = sorted({d["session"] for d in dets})
        marks = ",".join("?" * len(sessions))
        # Everything that fired in those sessions is context, including other categories.
        context = self.store.rows(f"SELECT n, rule_id, session FROM detections WHERE session IN ({marks})",  # noqa: S608
                                  *sessions)
        codes: dict[str, int] = {}
        for e in self.store.rows(f"SELECT data, session FROM events WHERE kind='dtc' AND session IN ({marks})",  # noqa: S608
                                 *sessions):
            for c in e["data"]["stored"] + e["data"]["pending"]:
                codes[c] = e["session"]
        latest = self.store.one("SELECT * FROM sessions WHERE n=?", sessions[-1])
        caps = (latest["capabilities"] or {}).get("signals", {})
        book = self.books.get(inv["category"])
        hyps = [self._score(inv_n, h, context, codes, sessions) for h in book.hypotheses] if book else []
        hyps.sort(key=lambda h: -h["score"])
        missing = [f"{SIGNALS[s].label}: {caps.get(s, 'unknown')} on this vehicle" for s in
                   (book.needs_signals if book else []) if caps.get(s) != "supported"]
        doc = {
            "hypotheses": hyps, "related_codes": sorted(codes), "missing_evidence": missing,
            "cannot_show": book.cannot_show if book else [], "safety": book.safety if book else [],
            "next_steps": list(dict.fromkeys(v for h in hyps[:3] for v in h["verify"]))[:8],
            "sessions": [public_id("sessions", s) for s in sessions],
            "occurrences": sum(d["count"] for d in dets),
            "ranking_note": "Scores rank hypotheses against each other. They are not probabilities or a diagnosis.",
        }
        sev = max(dets, key=lambda d: SEVERITIES.index(d["severity"]))
        self.store.update("investigations", inv_n, doc=doc, updated_at=now_iso(), severity=sev["severity"],
                          title=sev["title"], confidence=max(d["confidence"] for d in dets))
        return doc

    def _score(self, inv: int, h: Hypothesis, context: list, codes: dict, sessions: list[int]) -> dict:
        score, pro, con = h.prior, [], []
        for clues, sign, out, stance in ((h.supports, 1, pro, "supports"), (h.contradicts, -1, con, "contradicts")):
            for clue in clues:
                ids = self._match(inv, clue, context, codes, sessions, stance)
                if ids:
                    score += sign * clue.weight
                    out.append({"because": clue.because, "evidence": ids[:6]})
        return {"id": h.id, "title": h.title, "score": round(min(.95, max(.02, score)), 2),
                "supporting": pro, "contradicting": con, "verify": h.verify}

    def _match(self, inv: int, clue: Clue, context: list, codes: dict, sessions: list[int], stance: str) -> list[str]:
        if clue.rules:
            out = []
            for d in context:
                if d["rule_id"] in clue.rules:
                    ev = self.store.one("SELECT n FROM evidence WHERE detection=? ORDER BY n LIMIT 1", d["n"])
                    if ev:
                        out.append(public_id("evidence", ev["n"]))
            return out
        if clue.dtc:
            return [self._derived(inv, s, "dtc", c, None, f"{c} was reported during {public_id('sessions', s)}", stance)
                    for c, s in codes.items() if re.fullmatch(clue.dtc, c)]
        if clue.recurs:
            if len(sessions) < clue.recurs:
                return []
            return [self._derived(inv, sessions[-1], "history", "recurrence", len(sessions),
                                  f"Related findings in {len(sessions)} separate sessions", stance)]
        st = clue.stat
        n = sessions[-1]
        if st.stat == "warm_idle":
            row = (self.store.one("SELECT summary FROM sessions WHERE n=?", n)["summary"] or {}).get("warm_idle", {})
            value = row.get(st.signal)
        else:
            fn = {"min": "MIN", "max": "MAX", "mean": "AVG"}[st.stat]
            value = self.store.one(f"SELECT {fn}(value) v FROM samples WHERE session=? AND signal=?",  # noqa: S608
                                   n, st.signal)["v"]
        if value is None or not (value > st.value if st.op == ">" else value < st.value):
            return []
        sig = SIGNALS[st.signal]
        return [self._derived(inv, n, "statistic", f"{st.signal}.{st.stat}", round(value, 3),
                              f"{sig.label} {st.stat.replace('_', ' ')} was {value:.2f} {sig.unit} in "
                              f"{public_id('sessions', n)} ({st.op} {st.value:g})", stance)]

    def _derived(self, inv: int, session: int, kind: str, key: str, value, statement: str, stance: str) -> str:
        """Evidence computed by the investigator. Re-running updates the same row, so ids stay citable."""
        old = self.store.one("SELECT n FROM evidence WHERE investigation=? AND session=? AND kind=? AND signal=? "
                             "AND stance=? AND detection IS NULL", inv, session, kind, key, stance)
        if old:
            self.store.update("evidence", old["n"], value=value, statement=statement)
            return public_id("evidence", old["n"])
        return public_id("evidence", self.store.insert(
            "evidence", session=session, investigation=inv, kind=kind, stance=stance, signal=key, value=value,
            statement=statement))

    # -- user actions
    def set_status(self, inv: int, status: str, resolution: dict | None = None) -> None:
        if status not in ("open", "monitoring", "resolved", "dismissed"):
            raise ValueError(f"invalid status {status!r}")
        if status == "resolved" and not (resolution or {}).get("confirmed_cause"):
            raise ValueError("a resolved investigation needs the cause you confirmed")
        row = self.store.one("SELECT * FROM investigations WHERE n=?", inv)
        if row is None:
            raise KeyError(f"no investigation {inv}")
        cols = {"status": status, "updated_at": now_iso()}
        if resolution:
            cols["resolution"] = resolution | {"recorded_at": now_iso()}
        self.store.update("investigations", inv, **cols)
        self.store.audit("investigation_status", f"{public_id('investigations', inv)} -> {status}")
        if status == "resolved" and resolution.get("repair"):
            self.store.insert("maintenance", vehicle_id=row["vehicle_id"], kind="repair", title=resolution["repair"],
                              date=resolution.get("date") or datetime.now().date().isoformat(),
                              notes=resolution.get("outcome", ""), investigation=inv)
