"""Core proof: the read-only gate, protocol fixtures, and every scenario through the full pipeline."""
import pytest

from rangerdanger import reports
from rangerdanger.pipeline import Runner
from rangerdanger.protocol import obd
from rangerdanger.queries import Queries
from rangerdanger.safety import ProhibitedCommand, check
from rangerdanger.simulator.scenarios import SCENARIOS
from rangerdanger.store import Store


@pytest.mark.parametrize("cmd", ["04", "08", "0801", "1003", "1101", "221172", "2701", "2E", "2F", "3101", "34", "3E00",
                                 "ATMA", "ATSH 61 6A F1", "ATPP0CSV23", "ATSP1", "STPX", "0100\r04", "010C 04", "", "05"])
def test_prohibited_commands_are_rejected(cmd):
    with pytest.raises(ProhibitedCommand):
        check(cmd)


@pytest.mark.parametrize("cmd", ["0100", "01 0c", "03", "07", "020200", "0902", "0600", "ATRV", "ATTP1"])
def test_read_commands_are_allowed(cmd):
    assert check(cmd)


def test_j1850_fixture_and_damage():
    assert obd.parse_frames("41 6B 10 41 00 BE 1F B8 10 32")[0].source == 0x10
    with pytest.raises(obd.ProtocolError):
        obd.parse_frames("41 6B 10 41 00 BE 1F B8 11 32")


@pytest.mark.parametrize("sid", SCENARIOS)
def test_scenario_triggers_expected_rules(sid, tmp_path):
    store = Store(tmp_path / "t.db")
    session = Runner(store).simulate(sid, seed=7)
    q = Queries(store)
    fired = {d["rule_id"] for d in q.detections(session=session.id)}
    expected = set(SCENARIOS[sid].expects)
    assert expected <= fired
    if SCENARIOS[sid].category == "baseline":
        assert not fired
    for inv in q.investigations():
        assert q.investigation(inv["id"])["evidence"]
    assert "SYNTHETIC" in reports.html(reports.build(q, vehicle_id="sim-ranger", session=session.id))


def test_voltage_dips_do_not_blame_the_alternator(tmp_path):
    """Regression: brief dips used to pull the averages down and rank the alternator level with a bad connection."""
    store = Store(tmp_path / "t.db")
    runner, q = Runner(store), Queries(store)
    for seed in (104, 106, 108):
        runner.simulate("intermittent_electrical", seed=seed)
    inv = next(i for i in q.investigations() if i["category"] == "electrical")
    ranked = [h["id"] for h in q.investigation(inv["id"])["hypotheses"]]
    assert ranked[0] == "poor_connection"
    assert ranked[-1] == "charging_fault"
