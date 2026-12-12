---
name: add-vehicle-profile
description: Research and add a vehicle profile to RangerDanger. Use when asked to support another make, model, year or engine.
---

# Add a vehicle profile

A profile holds sourced expectations. Live discovery always overrides it. Example: `vehicle-profiles/ford/ranger-2004.yaml`.

1. **Find the protocol first.** The collector and simulator were built for SAE J1850 PWM. If the vehicle uses CAN, ISO 9141 or VPW, a profile alone does
   not make it work. Say so before going further.
2. **Research** engines, VIN position 8, modules and networks, supported services and PIDs, and typical values. Record each claim with its source, access date
   and confidence in `docs/research/`. Never use or post a real VIN. Cite facts; do not copy service manual tables.
3. **Write** `vehicle-profiles/<make>/<model>-<year>.yaml` with the same keys as the example: `id` (the path without `.yaml`), `make`, `model`, `year`,
   `verified_on_vehicle: false`, `protocol`, `connector`, `engines`, `modules`, `services`, `expected_unsupported`, `reference_values`.
   Use `confirmed`, `conditional` or `unsupported` with a confidence, and leave out what you could not source.
4. **Know what is still fixed to the Ranger.** Vehicles are created in `src/rangerdanger/store.py`, VIN position 8 is decoded in `identify.py`, and the
   engine choices are in `VehicleChange` in `api/app.py` and `engines` in the rules. Change only what the task needs.
5. **Check rules.** Thresholds were chosen for the 2004 Ranger. List those that may not fit; do not assume they carry over.
6. Run `uv run pytest`, and parse the file: `uv run python -c "import yaml,sys; yaml.safe_load(open(sys.argv[1], encoding='utf-8'))" <file>`.

Keep `verified_on_vehicle: false` until a compatibility report from a real vehicle supports changing it. Report what is sourced, inferred and unknown.
