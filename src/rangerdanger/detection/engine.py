"""Streaming rule evaluation. The same engine runs live and over recordings."""
from __future__ import annotations

import itertools
import re
import statistics
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field

from ..protocol.signals import SIGNALS
from .rules import Predicate, Rule

STALE_S = 30.0
_OPS = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "<": lambda a, b: a < b,
        "<=": lambda a, b: a <= b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b}


@dataclass
class Evidence:
    kind: str  # telemetry | dtc | event | readiness | history
    statement: str
    t0: float
    t1: float
    signal: str | None = None
    value: float | None = None


@dataclass
class Firing:
    rule: Rule
    t: float
    confidence: float
    evidence: list[Evidence]
    repeat: bool = False


@dataclass
class Context:
    """What the rules may know beyond this session's stream."""
    supported: set[str] = field(default_factory=set)
    engine: str = "unconfirmed"
    baselines: dict[str, tuple[float, float, int]] = field(default_factory=dict)  # mean, std, sessions
    dtc_history: list[set[str]] = field(default_factory=list)  # newest first, earlier sessions only
    rule_history: list[set[str]] = field(default_factory=list)  # newest first, earlier sessions only


@dataclass
class _State:
    since: float | None = None
    active: bool = False
    last_true: float = -1e9
    fired_at: float = -1e9
    fires: int = 0


class Series:
    """Append-only series trimmed to the longest window any rule needs."""

    def __init__(self) -> None:
        self.t: list[float] = []
        self.v: list[float] = []

    def add(self, t: float, v: float, keep: float) -> None:
        self.t.append(t)
        self.v.append(v)
        if len(self.t) > 512 and self.t[0] < t - 2 * keep:
            cut = bisect_left(self.t, t - keep)
            del self.t[:cut], self.v[:cut]

    def window(self, t0: float, t1: float) -> tuple[list[float], list[float]]:
        a, b = bisect_left(self.t, t0), bisect_right(self.t, t1)
        return self.t[a:b], self.v[a:b]

    def at(self, t: float) -> float | None:
        i = bisect_right(self.t, t) - 1
        return self.v[i] if i >= 0 and t - self.t[i] <= STALE_S else None


class RuleEngine:
    def __init__(self, rules: list[Rule], ctx: Context) -> None:
        self.ctx = ctx
        self.series: dict[str, Series] = defaultdict(Series)
        self.events: list[tuple[float, str, dict]] = []
        self.dtcs: dict[str, dict[str, float]] = {"stored": {}, "pending": {}}
        self.readiness: tuple[float, dict] | None = None
        self.started = None
        self.rules, self.skipped = [], {}
        for r in rules:
            missing = r.required_signals() - ctx.supported
            if not r.enabled:
                self.skipped[r.id] = "disabled"
            elif missing:
                self.skipped[r.id] = f"needs unsupported signals: {', '.join(sorted(missing))}"
            elif r.engines and ctx.engine not in r.engines:
                self.skipped[r.id] = f"applies to {', '.join(r.engines)}; vehicle engine is {ctx.engine}"
            else:
                self.rules.append(r)
        # A rule's suppressors are evaluated first so suppression works within one tick.
        self.rules.sort(key=lambda r: len(r.suppressed_by))
        self.state = {r.id: _State() for r in self.rules}
        self.keep = max([p.window_s or 0 for r in self.rules for p in r.condition.leaves()] + [60.0]) + STALE_S

    # -- input
    def sample(self, t: float, signal: str, value: float) -> None:
        self.series[signal].add(t, value, self.keep)

    def event(self, t: float, kind: str, data: dict) -> None:
        if kind == "dtc":
            for state in ("stored", "pending"):
                current = data.get(state, [])
                known = self.dtcs[state]
                self.dtcs[state] = {c: known.get(c, t) for c in current}
        elif kind == "readiness":
            self.readiness = (t, data)
        self.events.append((t, kind, data))

    # -- evaluation
    def tick(self, t: float) -> list[Firing]:
        if self.started is None:
            self.started = t
        out = []
        for rule in self.rules:
            st = self.state[rule.id]
            evidence: list[Evidence] = []
            blocked = any(self.state[s].active for s in rule.suppressed_by if s in self.state)
            if not blocked and self._eval(rule.condition, t, evidence):
                st.last_true = t
                st.since = t if st.since is None else st.since
                if not st.active and t - st.since >= rule.for_s:
                    st.active = True
                    if t - st.fired_at >= rule.cooldown_s:
                        st.fired_at = t
                        st.fires += 1
                        if rule.for_s:
                            for e in evidence:
                                e.t0 = min(e.t0, st.since)
                        out.append(Firing(rule, t, self._confidence(rule, t), evidence, st.fires > 1))
            else:
                st.since = None
                if st.active and t - st.last_true >= rule.clear_s:
                    st.active = False
        return out

    def active(self) -> list[str]:
        return [k for k, s in self.state.items() if s.active]

    def _confidence(self, rule: Rule, t: float) -> float:
        """Rule confidence, reduced when the data feeding it is noisy."""
        if rule.category in ("communication", "data_quality"):
            return rule.confidence
        bad = sum(1 for et, k, _ in self.events if k == "comm_error" and t - et <= 60)
        good = len(self.series["latency_ms"].window(t - 60, t)[0]) or 1
        return round(rule.confidence * (1 - min(.5, bad / (bad + good))), 2)

    def _eval(self, p: Predicate, t: float, ev: list[Evidence]) -> bool:
        if p.all is not None:
            found: list[Evidence] = []
            ok = all(self._eval(c, t, found) for c in p.all)
            if ok:
                ev += found
            return ok
        if p.any is not None:
            return any([self._eval(c, t, ev) for c in p.any])  # noqa: C419  collect evidence from every branch
        if p.signal:
            return self._signal(p, t, ev)
        if p.dtc:
            return self._dtc(p, t, ev)
        if p.event:
            hits = [et for et, k, _ in self.events if k == p.event and t - et <= p.window_s]
            if len(hits) < p.count_ge:
                return False
            ev.append(Evidence("event", f"{len(hits)} {p.event.replace('_', ' ')} events within "
                                        f"{p.window_s:g} s (rule needs {p.count_ge})", hits[0], hits[-1],
                               value=len(hits)))
            return True
        if p.monitors_incomplete_ge is not None:
            if not self.readiness:
                return False
            rt, data = self.readiness
            names = [k for k, v in data["monitors"].items() if v == "incomplete"]
            if len(names) < p.monitors_incomplete_ge:
                return False
            ev.append(Evidence("readiness", f"Readiness monitors incomplete: {', '.join(names)}", rt, rt,
                               value=len(names)))
            return True
        r = p.recurrence
        hits = sum(r.rule in s for s in self.ctx.rule_history[: r.last_sessions])
        active_now = self.state.get(r.rule) and self.state[r.rule].fires > 0
        if not active_now or hits + 1 < r.sessions_ge:
            return False
        ev.append(Evidence("history", f"Rule {r.rule} fired in this session and {hits} of the previous "
                                      f"{min(len(self.ctx.rule_history), r.last_sessions)} sessions", t, t, value=hits + 1))
        return True

    def _signal(self, p: Predicate, t: float, ev: list[Evidence]) -> bool:
        s = self.series[p.signal]
        sig = SIGNALS[p.signal]
        if p.agg == "age":
            if p.signal not in self.ctx.supported:
                return False
            value = t - (s.t[-1] if s.t else self.started)
            t0, unit, what = t - value, "s", f"{sig.label} has not updated for"
        elif p.agg == "last":
            if not s.t or t - s.t[-1] > STALE_S:
                return False
            value, t0, unit, what = s.v[-1], s.t[-1], sig.unit, f"{sig.label} ="
        else:
            ts, vs = s.window(t - p.window_s, t)
            if p.where:
                keep = [i for i, x in enumerate(ts) if all(
                    (w := self.series[c.signal].at(x)) is not None and _OPS[c.op](w, c.value) for c in p.where)]
                ts, vs = [ts[i] for i in keep], [vs[i] for i in keep]
            if len(ts) < p.min_samples or (not p.where and ts[-1] - ts[0] < .6 * p.window_s):
                return False
            value = self._aggregate(p, ts, vs)
            t0, unit = ts[0], {"rate": f"{sig.unit}/s", "count": "", "crossings": ""}.get(p.agg, sig.unit)
            cond = " while " + " and ".join(f"{w.signal} {w.op} {w.value:g}" for w in p.where) if p.where else ""
            what = f"{sig.label} {p.agg} over {p.window_s:g} s{cond} ="
        if p.baseline:
            base = self.ctx.baselines.get(p.signal)
            if not base or base[2] < p.baseline.min_sessions:
                return False
            mean, std, n = base
            delta = max(p.baseline.sigma * std, p.baseline.min_delta)
            ok = value > mean + delta if p.op in (">", ">=") else value < mean - delta if p.op else \
                abs(value - mean) > delta
            target = f"baseline {mean:.2f} ± {delta:.2f} from {n} earlier sessions"
        elif p.than:
            other = self.series[p.than.signal].at(t)
            if other is None:
                return False
            limit = other * p.than.times + p.than.plus
            ok, target = _OPS[p.op](value, limit), f"{p.op} {limit:.2f} derived from {p.than.signal}"
        else:
            ok, target = _OPS[p.op](value, p.value), f"{p.op} {p.value:g}"
        if ok:
            ev.append(Evidence("telemetry", f"{what} {value:.2f} {unit} ({target})".replace("  ", " "), t0, t,
                               p.signal, round(value, 3)))
        return ok

    @staticmethod
    def _aggregate(p: Predicate, ts: list[float], vs: list[float]) -> float:
        match p.agg:
            case "mean": return statistics.fmean(vs)
            case "min": return min(vs)
            case "max": return max(vs)
            case "std": return statistics.pstdev(vs)
            case "range": return max(vs) - min(vs)
            case "count": return len(vs)
            case "rate": return (vs[-1] - vs[0]) / max(ts[-1] - ts[0], .1)
            case "crossings": return sum((a < p.level) != (b < p.level) for a, b in itertools.pairwise(vs))
        raise AssertionError(p.agg)

    def _dtc(self, p: Predicate, t: float, ev: list[Evidence]) -> bool:
        rx = re.compile(p.dtc)
        hits = {}
        for state in ("stored", "pending") if p.state == "any" else (p.state,):
            for code, seen in self.dtcs[state].items():
                if rx.fullmatch(code):
                    hits.setdefault(code, (state, seen))
        if p.sessions_ge:
            hits = {c: v for c, v in hits.items()
                    if 1 + sum(c in s for s in self.ctx.dtc_history) >= p.sessions_ge}
        if p.new and self.ctx.dtc_history:
            hits = {c: v for c, v in hits.items() if c not in self.ctx.dtc_history[0]}
        if len(hits) < p.count_ge:
            return False
        for code, (state, seen) in hits.items():
            extra = ""
            if p.sessions_ge:
                extra = f"; also present in {sum(code in s for s in self.ctx.dtc_history)} earlier sessions"
            ev.append(Evidence("dtc", f"{code} reported as {state}{extra}", seen, t))
        return True
