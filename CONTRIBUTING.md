# Contributing

Thank you for helping. Contributions are accepted under the [Apache-2.0 licence](LICENSE).

## Ground rules

- **Read-only, always.** Changes that clear codes, drive actuators, code or flash modules, or send custom messages are declined.
- **Be honest about testing.** Say "simulator only" when that is the case. Nothing has been tested on a real truck so far.
- **No private data.** No VINs (a made-up one is fine), recordings, databases, number plates or personal paths.
- **Sources, not copies.** Cite facts and write your own words. Do not copy code, tables or text from GPL or non-commercial projects, or from service manuals.

## Set up and check

```powershell
scripts\setup.ps1
scripts\test.ps1            # -EndToEnd adds browser tests; first run: npx playwright install chromium (in apps\dashboard)
```

Without PowerShell: `uv sync`, `uv run ruff check src tests`, `uv run pytest`, and in `apps/dashboard` `npm ci`, `npm run typecheck`, `npm run build`.
Keep pull requests small, with a test for anything that can break.

## Add a detection rule

1. **Find a source.** Open it, read it, and add it to `rules/sources.yaml` with the access date. If a number is your judgement, say so in `threshold_basis`.
2. **Check the data exists.** Signals are in `src/rangerdanger/protocol/signals.py`. Expect about one sample per second at best, and not at the same instant.
3. **Write the rule** in the matching `rules/*.yaml` file, following [docs/RULES.md](docs/RULES.md). Describe what was observed, not what is broken. List
   innocent explanations under `false_positives`.
4. **Link it to causes.** If it changes how likely a cause is, add the rule id to a hypothesis in the matching `playbooks/*.yaml`, for or against.
5. **Add a scenario** in `src/rangerdanger/simulator/scenarios.py`:
   - a `Scenario` in `_LIST`, reusing a fault kind from `simulator/vehicle.py` if one fits (a new kind needs a small change there);
   - the rule id in `_EXPECTS`.

   If the simulator cannot show the fault, add a hand-made stream to `CASES` in `tests/test_rules.py` instead.
6. **Test it:** `uv run rangerdanger simulate <scenario>`, then `uv run pytest`. The tests fail if the rule does not fire, or if any rule fires on a healthy scenario.

## Add a vehicle or report a result

Vehicle profiles are in `vehicle-profiles/`. Keep `verified_on_vehicle: false` until someone has connected that vehicle, and note sources in
`docs/research/`. Live discovery always overrides the profile. To report how a real vehicle behaved, use the compatibility report issue template.

## Dependencies

Prefer the standard library. A new dependency needs a permissive licence, a reason in the pull request, and a line in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
