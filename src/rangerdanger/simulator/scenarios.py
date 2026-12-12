"""Explicitly synthetic scenarios. `expects` lists detection rules the scenario must trigger;
`tests/test_scenarios.py` proves it, and proves the healthy scenarios trigger nothing."""
from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Fault:
    kind: str
    start: float = 0
    end: float = 1e9
    level: float = 1.0


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    description: str
    category: str
    duration: float = 240
    drive: str = "idle"  # idle | drive | koeo (key on, engine off)
    start_coolant: float = 88
    ambient: float = 22
    faults: tuple[Fault, ...] = ()
    dtcs: tuple[tuple[float, str, str], ...] = ()  # (time, code, stored|pending)
    incomplete: tuple[str, ...] = ()  # monitors reported incomplete
    expects: tuple[str, ...] = ()

    def public(self) -> dict:
        return {"id": self.id, "title": self.title, "description": self.description,
                "category": self.category, "duration_s": self.duration, "drive": self.drive,
                "expects": list(self.expects), "synthetic": True}


_F = Fault
_LIST = [
    Scenario("healthy_idle", "Healthy idle", "Warm engine idling normally.", "baseline", 180),
    Scenario("normal_drive", "Normal driving", "Warm engine, mixed town and cruise driving.", "baseline", 600,
             "drive"),
    Scenario("cold_start", "Cold start", "Overnight cold soak, start and warm-up at idle and light driving.",
             "baseline", 900, "drive", start_coolant=8, ambient=8),
    Scenario("warm_start", "Warm start", "Restart after a short stop.", "baseline", 180, start_coolant=72),
    Scenario("low_battery", "Low battery voltage", "Key on, engine off, with a low resting voltage, then a slow start.",
             "electrical", 180, faults=(_F("low_battery"),)),
    Scenario("charging_fault", "Charging abnormality", "Charging stops at 60 s and system voltage sags.",
             "electrical", 300, "drive", faults=(_F("no_charge", 60),)),
    Scenario("overcharge", "Overcharging", "System voltage climbs above the normal range from 60 s.",
             "electrical", 240, "drive", faults=(_F("overcharge", 60),)),
    Scenario("intermittent_electrical", "Intermittent electrical fault",
             "Brief voltage dips, adapter resets and lost replies. Modelled on an intermittent no-start. "
             "The cause is deliberately not identifiable from telemetry alone.",
             "electrical", 300, faults=(_F("dips", 15),)),
    Scenario("overheating", "Overheating", "Coolant temperature climbs from 60 s while idling.", "cooling", 420,
             faults=(_F("overheat", 60),)),
    Scenario("stuck_thermostat", "Slow warm-up", "Coolant never reaches normal temperature in a long drive.",
             "cooling", 1200, "drive", start_coolant=10, ambient=10, faults=(_F("thermostat"),),
             dtcs=((1000, "P0128", "pending"),)),
    Scenario("vacuum_leak", "Lean at idle", "Positive trims at idle that shrink with load: unmetered air pattern.",
             "fuel", 480, "drive", faults=(_F("vacuum_leak", 10),),
             dtcs=((300, "P0171", "pending"), (300, "P0174", "pending"))),
    Scenario("lean_under_load", "Lean under load", "Positive trims that grow with load: fuel delivery or MAF pattern.",
             "fuel", 480, "drive", faults=(_F("fuel_delivery", 10),), dtcs=((350, "P0171", "stored"),)),
    Scenario("rich_running", "Running rich", "Strongly negative fuel trims on both banks.", "fuel", 300, "drive",
             faults=(_F("rich", 10),), dtcs=((250, "P0172", "pending"),)),
    Scenario("misfire", "Cylinder misfire codes", "Unstable idle with misfire codes.", "engine", 240,
             faults=(_F("misfire", 30),), dtcs=((60, "P0303", "pending"), (120, "P0303", "stored"))),
    Scenario("maf_failure", "MAF sensor failure", "Airflow reading drops to zero with the engine running.", "sensor",
             240, "drive", faults=(_F("maf_zero", 60),), dtcs=((90, "P0102", "stored"),)),
    Scenario("ect_failure", "Coolant sensor failure", "Coolant reading drops to -40 °C instantly.", "sensor", 240,
             faults=(_F("ect_open", 60),), dtcs=((90, "P0118", "stored"),)),
    Scenario("o2_stuck", "Upstream O2 sensor flat", "Bank 1 upstream sensor stops switching.", "fuel", 300, "drive",
             faults=(_F("o2_flat", 40),), dtcs=((200, "P0133", "pending"),)),
    Scenario("catalyst_weak", "Weak catalyst pattern", "Downstream sensor mirrors the upstream sensor.", "emissions",
             480, "drive", faults=(_F("catalyst", 0),), dtcs=((300, "P0420", "stored"),)),
    Scenario("readiness_reset", "Readiness monitors reset", "Monitors incomplete, as after a battery disconnect.",
             "emissions", 180, dtcs=((0, "P1000", "stored"),),
             incomplete=("catalyst", "evap", "o2_sensor", "o2_heater", "egr")),
    Scenario("bank_imbalance", "One bank lean", "Bank 1 trims run far above bank 2.", "fuel", 400, "drive",
             faults=(_F("bank1_lean", 10),)),
    Scenario("tps_fault", "Throttle sensor fault", "Throttle reads wide open while load stays low.", "sensor", 180,
             faults=(_F("tps_high", 60),), dtcs=((90, "P0121", "pending"),)),
    Scenario("vss_failure", "Speed signal lost", "Vehicle speed reads zero during a drive.", "sensor", 300, "drive",
             faults=(_F("vss_dead", 60),), dtcs=((120, "P0500", "stored"),)),
    Scenario("stall", "Engine stalls", "The engine stops at idle and the PCM keeps answering.", "engine", 150,
             faults=(_F("stall", 60),)),
    Scenario("adapter_disconnect", "Adapter disconnects", "The adapter link drops repeatedly and recovers.", "data",
             240, faults=(_F("disconnect", 40, 46), _F("disconnect", 90, 96), _F("disconnect", 140, 146))),
    Scenario("unsupported_pids", "Few supported PIDs", "The PCM answers only a small set of PIDs.", "data", 120,
             faults=(_F("few_pids"),)),
    Scenario("malformed", "Malformed replies", "About one reply in six is corrupted.", "data", 180,
             faults=(_F("corrupt", 10, level=0.17),)),
    Scenario("slow_bus", "Very slow replies", "Replies take around 900 ms.", "data", 240,
             faults=(_F("slow", 10),)),
    Scenario("missing_telemetry", "Missing telemetry", "Coolant and airflow stop answering.", "data", 240,
             faults=(_F("no_data", 60),)),
    Scenario("transmission_code", "Transmission code", "Torque converter clutch code during a drive.",
             "transmission", 300, "drive", dtcs=((120, "P0741", "stored"),)),
]
# Rules each scenario must trigger, whatever the seed.
_EXPECTS = {
    "low_battery": ("RD-ELEC-003",),
    "charging_fault": ("RD-ELEC-007",),
    "overcharge": ("RD-ELEC-002",),
    "intermittent_electrical": ("RD-ELEC-004", "RD-COMM-002",),
    "overheating": ("RD-COOL-001", "RD-COOL-002", "RD-COOL-005",),
    "stuck_thermostat": ("RD-COOL-003",),
    "vacuum_leak": ("RD-FUEL-001", "RD-FUEL-002",),
    "lean_under_load": ("RD-FUEL-003",),
    "rich_running": ("RD-FUEL-004",),
    "misfire": ("RD-MISF-001", "RD-IDLE-001",),
    "maf_failure": ("RD-AIR-002",),
    "ect_failure": ("RD-PLAUS-001", "RD-PLAUS-004",),
    "o2_stuck": ("RD-O2-001", "RD-O2-002",),
    "catalyst_weak": ("RD-EMIS-001", "RD-EMIS-003",),
    "readiness_reset": ("RD-EMIS-002",),
    "bank_imbalance": ("RD-FUEL-005",),
    "tps_fault": ("RD-PLAUS-002",),
    "vss_failure": ("RD-PLAUS-003",),
    "stall": ("RD-IDLE-002",),
    "adapter_disconnect": ("RD-COMM-002",),
    "malformed": ("RD-COMM-001",),
    "slow_bus": ("RD-DATA-002",),
    "missing_telemetry": ("RD-DATA-001",),
    "transmission_code": ("RD-TRANS-001",),
}
SCENARIOS: dict[str, Scenario] = {s.id: replace(s, expects=_EXPECTS.get(s.id, ())) for s in _LIST}
