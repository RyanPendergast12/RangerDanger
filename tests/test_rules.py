"""Rules that no scenario reaches, driven by hand-made streams. Also: every rule is exercised somewhere."""
import pytest
from pydantic import ValidationError

from rangerdanger import config
from rangerdanger.detection.engine import Context, RuleEngine
from rangerdanger.detection.rules import load_rules, parse_rule
from rangerdanger.investigation.investigator import load_playbooks
from rangerdanger.protocol.signals import SIGNALS
from rangerdanger.simulator.scenarios import SCENARIOS

RULES = {r.id: r for r in load_rules(config.RULES_DIR)}
WARM_IDLE = {"rpm": 850, "speed": 0, "coolant_temp": 90, "intake_temp": 30, "engine_load": 18, "throttle": 15,
             "maf": 4.5, "adapter_voltage": 14.0, "latency_ms": 90, "trim_total_1": 1, "trim_total_2": 1}
BASE = {"adapter_voltage": (14.0, .05, 5), "rpm": (850.0, 5.0, 5), "engine_load": (18.0, .5, 5), "maf": (4.5, .1, 5)}


def run(rule_id, values, *, seconds=200, events=(), **ctx):
    """Feed constant values (or functions of time) once per second; return firings of one rule (None = all)."""
    engine = RuleEngine(list(RULES.values()), Context(supported=set(SIGNALS), **ctx))
    out, queue = [], sorted(events, key=lambda e: e[0])
    for t in range(seconds):
        while queue and queue[0][0] <= t:
            engine.event(*queue.pop(0))
        for k, v in (WARM_IDLE | {"engine_on_s": t} | values).items():
            engine.sample(t, k, v(t) if callable(v) else v)
        out += [f for f in engine.tick(t) if rule_id in (None, f.rule.id)]
    return out


CASES = {
    "RD-ELEC-001": {"values": {"adapter_voltage": 12.8}},
    "RD-ELEC-005": {"values": {"adapter_voltage": lambda t: 10 if t in (60, 61) else 14}, "rule_history": [{"RD-ELEC-004"}]},
    "RD-ELEC-006": {"values": {}, "events": [(5, "dtc", {"stored": ["P0562"], "pending": []})]},
    "RD-ELEC-008": {"values": {"adapter_voltage": 13.5}, "baselines": BASE},
    "RD-COOL-004": {"values": {"coolant_temp": lambda t: 90 if t < 60 else 70, "speed": 80, "rpm": 2000}, "seconds": 700},
    "RD-AIR-001": {"values": {"maf": 1.0}},
    "RD-IDLE-003": {"values": {"rpm": 1050}, "baselines": BASE},
    "RD-LOAD-001": {"values": {"engine_load": 30, "maf": 7.0}, "baselines": BASE},
    "RD-TRANS-002": {"values": {}, "events": [(5, "dtc", {"stored": ["P0713"], "pending": []})]},
    "RD-DTC-001": {"values": {}, "events": [(5, "dtc", {"stored": ["P0455"], "pending": []})], "dtc_history": [set()]},
    "RD-DTC-002": {"values": {}, "events": [(5, "dtc", {"stored": ["P0455"], "pending": []})],
                       "dtc_history": [{"P0455"}, set(), {"P0455"}]},
}


@pytest.mark.parametrize("rule_id", CASES)
def test_rule_fires_with_evidence(rule_id):
    firings = run(rule_id, **CASES[rule_id])
    assert firings
    assert all(f.evidence for f in firings)


def test_no_rule_fires_on_steady_healthy_idle():
    healthy = {"o2_b1s1": lambda t: .2 if t % 3 else .8, "o2_b2s1": lambda t: .8 if t % 3 else .2,
               "o2_b1s2": .65, "o2_b2s2": .65}
    assert not run(None, healthy, seconds=1000, baselines=BASE, dtc_history=[set()], rule_history=[set()])


def test_every_rule_is_exercised():
    covered = set(CASES) | {r for s in SCENARIOS.values() for r in s.expects}
    assert set(RULES) == covered


def test_near_misses_stay_quiet():
    assert not run("RD-ELEC-001", {"adapter_voltage": 13.1})
    assert not run("RD-COOL-001", {"coolant_temp": lambda t: 125 if t == 50 else 95})  # one spike
    assert not run("RD-DTC-001", {}, events=[(5, "dtc", {"stored": ["P0455"], "pending": []})], dtc_history=[{"P0455"}])
    assert not run("RD-ELEC-008", {"adapter_voltage": 13.5}, baselines={"adapter_voltage": (14.0, .05, 2)})


def test_unsupported_signal_is_skipped_not_passed():
    engine = RuleEngine(list(RULES.values()), Context(supported={"rpm", "latency_ms"}))
    assert "coolant_temp" in engine.skipped["RD-COOL-002"]


def test_noisy_data_lowers_confidence():
    errors = [(t, "comm_error", {"kind": "no_data"}) for t in range(0, 200, 4)]
    clean, noisy = run("RD-ELEC-001", {"adapter_voltage": 12.8}), run(
        "RD-ELEC-001", {"adapter_voltage": 12.8}, events=errors)
    assert noisy[0].confidence < clean[0].confidence


def test_cooldown_and_suppression():
    flapping = {"adapter_voltage": lambda t: 10 if t % 40 in (30, 31) else 14}
    assert 2 <= len(run("RD-ELEC-004", flapping)) <= 5
    assert not run("RD-COOL-002", {"coolant_temp": 121})  # RD-COOL-001 is active instead


def test_bad_rules_are_rejected():
    good = RULES["RD-ELEC-002"].model_dump_json(exclude_none=True, exclude_defaults=True)
    assert parse_rule(good).id == "RD-ELEC-002"
    for old, new in (('"adapter_voltage"', '"flux"'), ('"window_s":30.0,', ""), ('"false_positives"', '"oops"')):
        assert old in good
        with pytest.raises(ValidationError):
            parse_rule(good.replace(old, new))


def test_playbooks_only_reference_real_rules():
    for book in load_playbooks().values():
        for h in book.hypotheses:
            for clue in h.supports + h.contradicts:
                assert sum(x is not None for x in (clue.rules, clue.dtc, clue.stat, clue.recurs)) == 1
                assert set(clue.rules or []) <= set(RULES)
