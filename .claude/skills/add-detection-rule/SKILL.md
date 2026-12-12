---
name: add-detection-rule
description: Add or change a RangerDanger detection rule with a source, a playbook link, a scenario and tests. Use when asked to detect a new fault, add a rule, or change a threshold.
---

# Add a detection rule

Format reference: `docs/RULES.md`. Background and thresholds: `docs/research/agents/06-detection.md`.

1. Check that no existing rule covers it: `grep -rn "title:" rules/`. Prefer improving one.
2. Check that the signals exist in `src/rangerdanger/protocol/signals.py` and whether the 2004 Ranger is expected to support them
   (`expected_unsupported` in `vehicle-profiles/ford/ranger-2004.yaml`). If it cannot be seen over OBD, stop and say so.
3. Open and read a source. Add it to `rules/sources.yaml` with today's date. Without a source, call the number judgement in `threshold_basis`.
4. Add the rule to the matching `rules/*.yaml` with the next free id in its family. Describe the observation. List innocent explanations.
5. If it bears on a cause, add its id to `supports` or `contradicts` of a hypothesis in `playbooks/`.
6. Add a scenario: `_LIST` and `_EXPECTS` in `src/rangerdanger/simulator/scenarios.py`. If the simulator cannot show the fault, add a stream
   to `CASES` in `tests/test_rules.py`.
7. Run:

   ```powershell
   uv run rangerdanger simulate <scenario>
   uv run pytest
   uv run ruff check src tests
   ```

Done when the rule fires on its scenario, healthy scenarios stay silent, and neighbouring scenarios gained no surprising findings. Report the
source, the false-positive risks, and that it was tested on synthetic data only.
