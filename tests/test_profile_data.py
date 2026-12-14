"""Data files (profile, rules, playbooks, knowledge cards) keep their evidence labels and stay free of owner-private facts.

Paths come from `config`, so RANGERDANGER_ROOT can point these tests at another copy of the repository.
"""
import fnmatch
import json
import re

import pytest
import yaml

from rangerdanger import config
from rangerdanger.detection.rules import load_rules, parse_rule
from rangerdanger.investigation.investigator import load_playbooks
from rangerdanger.queries import knowledge_chunks

CLASSES = {"MANUFACTURER-CONFIRMED", "AUTHORITATIVE-RESEARCH", "COMMUNITY-REPORTED", "UNVERIFIED-ASSUMPTION", "OWNER-REPORTED"}
PROFILE = config.PROFILE_DIR / "ford" / "ranger-2004.yaml"
EXAMPLE = config.PROFILE_DIR / "ford" / "ranger-2004.local.example.yaml"
VIN_LIKE = re.compile(r"\b(?=[A-HJ-NPR-Z0-9]*\d)(?=[A-HJ-NPR-Z0-9]*[A-HJ-NPR-Z])[A-HJ-NPR-Z0-9]{17}\b")
# Facts that belong to one particular truck. They live in the local overlay, never in public files.
PRIVATE = [r"\bE4\b", r"\bR7\b", r"\b5,?040\b", r"\b59-C\b", r"Vermilion", r"\b2,?750\b", r"\bP245/75R16\b", r"\bInterstate\b"]
PUBLIC_FILES = [PROFILE, *config.RULES_DIR.glob("*.yaml"), *config.PLAYBOOK_DIR.glob("*.yaml"),
                *config.KNOWLEDGE_DIR.glob("*.md"), *config.KNOWLEDGE_DIR.glob("*.yaml")]


@pytest.fixture(scope="module")
def profile():
    return yaml.safe_load(PROFILE.read_text(encoding="utf-8"))


def test_profile_rows_carry_evidence_and_source(profile):
    rows = [*profile["engines"], *profile["transmissions"], *profile["modules"], *profile["reference_values"]]
    assert rows
    for r in rows:
        assert r.get("evidence") in CLASSES, r
        assert str(r.get("source", "")).strip(), r
    for v in profile["engines"][1]["variants"]:
        assert v["evidence"] in CLASSES and v["source"]


def test_profile_has_no_vin_and_no_owner_private_facts():
    for path in PUBLIC_FILES:
        text = path.read_text(encoding="utf-8")
        assert not VIN_LIKE.search(text), f"VIN-like string in {path.name}"
        for pattern in PRIVATE:
            assert not re.search(pattern, text), f"{pattern} in {path.name}"


def test_profile_corrections(profile):
    engines = {e["id"]: e for e in profile["engines"]}
    assert "V" not in engines["3.0L"]["vin8"]
    flex = engines["3.0L"]["variants"][0]
    assert flex["vin8"] == "V" and flex["status"] != "confirmed"
    trans = {t["code"]: t for t in profile["transmissions"]}
    assert "5R44E" in trans["D"]["name"] and "manual" not in trans["D"]["name"].lower()
    idle = [r for r in profile["reference_values"] if r["signal"] == "rpm"]
    assert {str(r["3.0L"]) for r in idle} == {"880-920", "800-830"}
    cluster = next(m for m in profile["modules"] if m["name"] == "Instrument cluster")
    assert "unconfirmed" in cluster["network"] and cluster["reachable"] == "not_in_this_release"
    assert cluster["evidence"] == "UNVERIFIED-ASSUMPTION"
    assert profile["verified_on_vehicle"] is False


def test_no_universal_111_coolant_limit(profile):
    for r in profile["reference_values"]:
        if r["signal"] == "coolant_temp" and "verheat" in r["condition"]:
            assert r["evidence"] == "UNVERIFIED-ASSUMPTION" and "111" not in json.dumps(r)
    rule = next(r for r in load_rules(config.RULES_DIR) if r.id == "RD-COOL-002")
    basis = rule.threshold_basis.lower()
    assert "judgement" in basis and "2.3l" in basis and "hottest thermostat" not in basis


def test_local_overlay_example_is_clearly_fake():
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    assert data["example_only"] is True and data["schema"] == 1
    text = EXAMPLE.read_text(encoding="utf-8")
    assert not VIN_LIKE.search(text) and "EXAMPLE-ONLY" in text
    assert data["odometer"]["as_of"] == "2000-01-01" and data["battery"]["installed_date"] == "unknown"
    assert data["battery"]["health"] == "unknown"
    assert data["incident_log"][0]["attributed_to"] == "EXAMPLE-ONLY"


def test_gitignore_ignores_the_real_overlay_not_the_example():
    lines = [ln.strip() for ln in (config.ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()]
    assert "vehicle-profiles/**/*.local.yaml" in lines and "data/vehicle-local/" in lines
    assert not fnmatch.fnmatch(EXAMPLE.name, "*.local.yaml")
    assert fnmatch.fnmatch("ranger-2004.local.yaml", "*.local.yaml")


def test_rules_have_sources_false_positives_and_no_external_signal():
    rules = load_rules(config.RULES_DIR)
    ids = [r.id for r in rules]
    assert len(ids) == len(set(ids))
    for r in rules:
        assert r.false_positives and r.references and r.threshold_basis.strip(), r.id
        assert "logger_voltage" not in r.model_dump_json(), r.id
        text = f"{r.title} {r.description}".lower()
        assert "corrosion" not in text and "battery health" not in text, r.id
    good = next(r for r in rules if r.id == "RD-ELEC-002").model_dump_json(exclude_none=True, exclude_defaults=True)
    with pytest.raises(ValueError):
        parse_rule(good.replace('"adapter_voltage"', '"logger_voltage"'))


def test_judgement_is_stated_where_no_source_gives_the_number():
    for r in load_rules(config.RULES_DIR):
        if r.id in ("RD-COOL-001", "RD-COOL-002", "RD-ELEC-001", "RD-ELEC-003", "RD-AIR-001"):
            assert "judgement" in r.threshold_basis.lower(), r.id


def test_playbooks_unique_and_electrical_differential_is_complete():
    books = load_playbooks()
    assert "fuel_expenditure" in books and "electrical" in books
    assert len(books) == len(list(config.PLAYBOOK_DIR.glob("*.yaml")))
    for book in books.values():
        ids = [h.id for h in book.hypotheses]
        assert len(ids) == len(set(ids)), book.category
    elec = {h.id: h for h in books["electrical"].hypotheses}
    assert {"weak_battery", "degraded_battery", "terminal_corrosion", "poor_connection", "ground_resistance",
            "starter_circuit", "charging_fault", "adapter_contact"} <= set(elec)
    for h in elec.values():
        starts = {v.split(":")[0] for v in h.verify}
        assert starts <= {"OBD", "LOGGER", "MANUAL", "WOULD ARGUE AGAINST"}, h.id
        assert {"OBD", "MANUAL", "WOULD ARGUE AGAINST"} <= starts, h.id
    assert any("cannot show corrosion" in v for v in elec["terminal_corrosion"].verify)
    cannot = " ".join(books["electrical"].cannot_show).lower()
    assert "battery health" in cannot and "not battery terminal voltage" in cannot and "external logger" in cannot
    safety = " ".join(books["electrical"].safety).lower()
    assert "never bypass" in safety and "airbag" in safety


def test_fuel_playbook_decides_distance_price_economy_first_and_invents_no_mpg():
    book = load_playbooks()["fuel_expenditure"]
    first = book.hypotheses[0]
    assert first.id == "distance_or_price" and "decide first" in first.verify[0]
    text = yaml.safe_dump(book.model_dump())
    assert "illustrative" in text.lower() and "ID 20054" in text and "6x" in text
    assert "leak" in book.safety[0].lower() and "safety issue first" in book.safety[0].lower()
    assert {"thermostat_stuck_open", "maf_o2_fault", "misfire", "fuel_delivery_or_leak", "idling_short_trips",
            "brake_or_4wd_drag", "converter_clutch", "tire_pressure_drag", "air_conditioning_load"} <= {
        h.id for h in book.hypotheses}


def test_knowledge_cards_have_evidence_source_applicability_and_limits():
    path = config.KNOWLEDGE_DIR / "ranger-3.0.md"
    cards = [c for c in re.split(r"\n(?=## )", path.read_text(encoding="utf-8")) if c.startswith("## ")]
    assert len(cards) >= 12
    for card in cards:
        title = card.splitlines()[0]
        fields = dict(re.findall(r"^- (\w+): (.+)$", card, re.MULTILINE))
        assert {"evidence_class", "source", "applies_to", "limits"} <= set(fields), title
        assert all(fields[k].strip() for k in ("evidence_class", "source", "applies_to", "limits")), title
        assert set(re.findall(r"[A-Z]+(?:-[A-Z]+)+", fields["evidence_class"])) <= CLASSES, title
        if "Failure pattern" in title:
            assert fields["evidence_class"] == "COMMUNITY-REPORTED" and "never a diagnosis" in fields["limits"], title
        if "Recall" in title:
            assert "by VIN" in fields["limits"] and "does not say any recall applies" in fields["limits"]
    assert any(c["source"] == "knowledge/ranger-3.0.md" for c in knowledge_chunks())
