"""Knowledge retrieval: vehicle cards and code cards come with their evidence class, source and limits."""
import pytest

from rangerdanger.queries import Queries
from rangerdanger.store import Store


@pytest.fixture(scope="module")
def q(tmp_path_factory):
    return Queries(Store(tmp_path_factory.mktemp("k") / "t.db"))


@pytest.mark.parametrize("query,title_part,source", [
    ("cranking voltage", "Electrical", "knowledge/ranger-3.0.md"),
    ("thermostat", "Thermostat", "knowledge/ranger-3.0.md"),
    ("P0171", "P0171", "knowledge/dtc.yaml"),
    ("transmission code D", "Transmission: code D", "knowledge/ranger-3.0.md"),
    ("fuel spend 6x", "Fuel spend went up", "playbooks/fuel_expenditure.yaml"),
])
def test_queries_find_the_vehicle_specific_card_first(q, query, title_part, source):
    top = q.search_knowledge(query, 3)[0]
    assert title_part in top["title"] and top["source"] == source, [d["title"] for d in q.search_knowledge(query, 3)]
    assert top["evidence_class"] and top["limits"] is not None and "notes" in top


def test_cards_show_class_source_and_limits(q):
    card = q.search_knowledge("thermostat coolant temperature", 1)[0]
    assert "AUTHORITATIVE-RESEARCH" in card["evidence_class"] and card["cited_sources"] and card["limits"]
    assert card["vehicle_specific"] is True
    dtc = q.search_knowledge("P0171", 1)[0]
    assert dtc["kind"] == "dtc" and dtc["evidence_class"] == "AUTHORITATIVE-RESEARCH" and dtc["cited_sources"]
    assert any("not the part to replace" in n for n in dtc["notes"])


def test_community_cards_are_patterns_and_recalls_say_check_by_vin(q):
    pat = q.search_knowledge("camshaft synchroniser failure pattern", 1)[0]
    assert "COMMUNITY-REPORTED" in pat["evidence_class"]
    assert any("pattern to check, not a diagnosis" in n for n in pat["notes"])
    for query in ("recall pointers", "technical service bulletin pointers"):
        top = q.search_knowledge(query, 1)[0]
        assert any("check by VIN locally" in n for n in top["notes"]), top["title"]
