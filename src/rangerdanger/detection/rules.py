"""Detection rule schema (YAML). Documented in docs/RULES.md."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..protocol.signals import SIGNALS

Op = Literal[">", ">=", "<", "<=", "==", "!="]
Agg = Literal["last", "mean", "min", "max", "std", "range", "rate", "count", "crossings", "age"]


_DTC_PATTERN = r"(\(\?!P1000\))?[PCBU0-9A-F\[\]()|-]{1,120}(\{4\})?"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _known(name: str | None) -> str | None:
    if name is not None and name not in SIGNALS:
        raise ValueError(f"unknown signal {name!r}")
    if name is not None and SIGNALS[name].external:
        raise ValueError(f"{name!r} is imported from an external logger; rules cannot use it")
    return name


class Where(_Strict):
    signal: str
    op: Op
    value: float
    _sig = field_validator("signal")(_known)


class Than(_Strict):
    """Compare against another signal's latest value, scaled and shifted."""
    signal: str
    plus: float = 0
    times: float = 1
    _sig = field_validator("signal")(_known)


class Baseline(_Strict):
    """Compare against this vehicle's own warm-idle history."""
    sigma: float = Field(3, gt=0)
    min_delta: float = Field(gt=0)
    min_sessions: int = Field(3, ge=3)


class Recurrence(_Strict):
    rule: str
    sessions_ge: int = Field(2, ge=2)
    last_sessions: int = Field(10, ge=2, le=100)


class Predicate(_Strict):
    """Exactly one of: signal, dtc, event, monitors_incomplete_ge, recurrence, all, any."""
    signal: str | None = None
    agg: Agg = "last"
    window_s: float | None = Field(None, gt=0, le=900)
    min_samples: int = Field(3, ge=1)
    level: float | None = None
    where: list[Where] = []
    op: Op | None = None
    value: float | None = None
    than: Than | None = None
    baseline: Baseline | None = None

    dtc: str | None = None
    state: Literal["stored", "pending", "any"] = "any"
    new: bool = False  # only codes that were absent from the previous session
    event: str | None = None
    count_ge: int = Field(1, ge=1)
    sessions_ge: int | None = Field(None, ge=2)
    monitors_incomplete_ge: int | None = Field(None, ge=1)
    recurrence: Recurrence | None = None
    all: list[Predicate] | None = None
    any: list[Predicate] | None = None

    _sig = field_validator("signal")(_known)

    @field_validator("dtc")
    @classmethod
    def _regex(cls, v: str | None) -> str | None:
        if v is not None:
            # Deliberately narrow: general regular expressions can freeze the process.
            if not re.fullmatch(_DTC_PATTERN, v) or re.search(r"\(\||\|\||\|\)|\(\)", v):
                raise ValueError("a code pattern may use only letters, digits, [...], (...) and |")
            re.compile(v)
        return v

    @model_validator(mode="after")
    def _shape(self) -> Predicate:
        kinds = [k for k in ("signal", "dtc", "event", "monitors_incomplete_ge", "recurrence", "all", "any")
                 if getattr(self, k) is not None]
        if len(kinds) != 1:
            raise ValueError(f"a predicate needs exactly one kind, got {kinds or 'none'}")
        if self.signal:
            if self.op is None and self.baseline is None:
                raise ValueError("signal predicates need an op")
            targets = [x is not None for x in (self.value, self.than, self.baseline)]
            if sum(targets) != 1:
                raise ValueError("signal predicates need exactly one of value, than, baseline")
            if self.agg not in ("last", "age") and self.window_s is None:
                raise ValueError(f"agg {self.agg} needs window_s")
            if self.agg == "crossings" and self.level is None:
                raise ValueError("agg crossings needs level")
        if self.event and self.window_s is None:
            raise ValueError("event predicates need window_s")
        return self

    def leaves(self):
        for group in (self.all, self.any):
            for p in group or []:
                yield from p.leaves()
        if self.all is None and self.any is None:
            yield self


class Rule(_Strict):
    id: str = Field(pattern=r"^RD-[A-Z0-9]+-\d{3}$")
    title: str
    category: str
    severity: Literal["info", "low", "medium", "high", "critical"]
    confidence: float = Field(gt=0, le=1)
    description: str
    applicability: str
    engines: list[str] = []  # empty = any engine
    condition: Predicate
    for_s: float = Field(0, ge=0)
    clear_s: float = Field(30, ge=0)
    cooldown_s: float = Field(60, ge=0)
    suppressed_by: list[str] = []  # do not fire while any of these rules is active
    threshold_basis: str
    false_positives: list[str] = Field(min_length=1)
    references: list[str] = Field(min_length=1)
    enabled: bool = True

    @property
    def signals(self) -> set[str]:
        out = set()
        for p in self.condition.leaves():
            if p.signal:
                out |= {p.signal} | {w.signal for w in p.where} | ({p.than.signal} if p.than else set())
        return out

    def required_signals(self) -> set[str]:
        """Signals without which the condition cannot be met (members of `any` groups are optional)."""
        def walk(p: Predicate) -> set[str]:
            if p.all is not None:
                return set().union(*(walk(c) for c in p.all))
            if p.any is not None:
                return set.intersection(*(walk(c) for c in p.any)) if p.any else set()
            if not p.signal:
                return set()
            return {p.signal} | {w.signal for w in p.where} | ({p.than.signal} if p.than else set())
        return walk(self.condition)


def load_rules(directory: Path) -> list[Rule]:
    rules: dict[str, Rule] = {}
    known = load_sources(directory)
    for path in sorted(directory.glob("**/*.yaml")):
        if path.name == "sources.yaml":
            continue
        for doc in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            rule = Rule.model_validate(doc)
            if rule.id in rules:
                raise ValueError(f"duplicate rule id {rule.id} in {path.name}")
            if missing := [r for r in rule.references if r not in known]:
                raise ValueError(f"{rule.id} cites sources missing from sources.yaml: {missing}")
            rules[rule.id] = rule
    for rule in rules.values():
        refs = rule.suppressed_by + [p.recurrence.rule for p in rule.condition.leaves() if p.recurrence]
        if missing := [r for r in refs if r not in rules]:
            raise ValueError(f"{rule.id} refers to unknown rules {missing}")
    return list(rules.values())


def load_sources(directory: Path) -> dict[str, dict]:
    path = directory / "sources.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}


def parse_rule(text: str) -> Rule:
    if any(isinstance(t, yaml.AliasToken) for t in yaml.scan(text)):
        raise ValueError("YAML aliases are not allowed")
    doc = yaml.safe_load(text)
    if isinstance(doc, list) and len(doc) == 1:
        doc = doc[0]
    return Rule.model_validate(doc)
