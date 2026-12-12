# Rule format

Rules are YAML lists in `rules/*.yaml`, checked by `src/rangerdanger/detection/rules.py` at start-up. An unknown field,
signal, source or rule id is an error, not a warning. The engine evaluates every rule once per second, live and over
recordings alike. A firing rule is a **finding with evidence, never a proven fault**.

```yaml
- id: RD-ELEC-002
  title: System voltage too high
  category: electrical
  severity: high
  confidence: 0.75
  description: Voltage is above the normal regulated range while running.
  applicability: Any engine.
  condition:
    all:
      - {signal: rpm, op: ">", value: 600}
      - {signal: adapter_voltage, agg: mean, window_s: 30, min_samples: 5, op: ">", value: 15.2}
  threshold_basis: Sources give about 14.5 V as the usual upper limit. 15.2 V is judgement covering adapter error and cold weather.
  false_positives:
    - Adapter voltage reading not calibrated
  references: [AA1-CHARGING, RANGERSTATION-CHARGING, ELM327-DS]
```

## Rule fields

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | `RD-` + capitals or digits + `-` + three digits. Unique |
| `title`, `description` | yes | What was observed, not what is broken |
| `category` | yes | Groups findings into one investigation. Use the category of a file in `playbooks/` |
| `severity` | yes | `info`, `low`, `medium`, `high` or `critical`. `medium` and above open an investigation; lower ones join an open one |
| `confidence` | yes | Above 0, up to 1. Lowered by up to half when replies in the last 60 s were bad, except for the `communication` and `data_quality` categories |
| `applicability` | yes | Plain text: engines, states and needed signals |
| `engines` | no | Any of `2.3L`, `3.0L`, `4.0L`. The rule is skipped when the vehicle's engine is different **or unconfirmed**. Empty means all |
| `condition` | yes | One predicate, see below |
| `for_s` | no, 0 | The condition must hold this long without a break |
| `clear_s` | no, 30 | The rule stays active until the condition has been false this long |
| `cooldown_s` | no, 60 | Becoming active again sooner than this after the last firing is not reported |
| `suppressed_by` | no | Rule ids. While one of them is active, this rule does not fire |
| `threshold_basis` | yes | Where each number comes from, or that it is judgement |
| `false_positives` | yes, 1+ | Innocent explanations |
| `references` | yes, 1+ | Keys from `rules/sources.yaml` |
| `enabled` | no, true | `false` skips the rule |

## Predicates

Each predicate has **exactly one** kind: `signal`, `dtc`, `event`, `monitors_incomplete_ge`, `recurrence`, `all` or `any`.

### `signal`

| Field | Meaning |
|---|---|
| `signal` | A name from `src/rangerdanger/protocol/signals.py` (also at `/api/signals`) |
| `agg` | `last` (default), `mean`, `min`, `max`, `std`, `range`, `rate` (change per second), `count`, `crossings`, `age` (seconds since the last update) |
| `window_s` | Up to 900. Required for every `agg` except `last` and `age` |
| `min_samples` | Default 3. Applies to windows |
| `level` | The value to cross. Required for `crossings` |
| `where` | List of `{signal, op, value}`. Keeps only samples taken while these held. Windows only |
| `op` | `>`, `>=`, `<`, `<=`, `==` or `!=` |
| target | Exactly one of `value`, `than`, `baseline` |

- `than: {signal, plus: 0, times: 1}` compares with another signal's latest value, scaled then shifted.
- `baseline: {min_delta, sigma: 3, min_sessions: 3}` compares with this vehicle's own warm-idle average. The limit is the larger
  of `sigma` standard deviations and `min_delta`. Use `>` for above, `<` for below, or leave `op` out for either side. Baselines
  come from up to 20 earlier sessions that had no findings. Until `min_sessions` exist (never fewer than 3), the predicate is false.
- A value older than 30 s counts as missing, and missing data never meets a condition (except `age`).
- Without `where`, the samples must also span at least 60 % of the window.

### Other kinds

| Kind | Example | True when |
|---|---|---|
| `dtc` | `{dtc: "P030[0-8]", state: stored}` | A code matches the whole pattern ([syntax](#code-patterns)). `state` is `stored`, `pending` or `any` (default). `count_ge` asks for several codes, `sessions_ge` (2+) for the same code in that many sessions including this one, and `new: true` ignores codes present in the previous session |
| `event` | `{event: comm_error, window_s: 60, count_ge: 5}` | Enough events in the window. `window_s` is required |
| `monitors_incomplete_ge` | `{monitors_incomplete_ge: 2}` | At least this many readiness monitors are incomplete |
| `recurrence` | `recurrence: {rule: RD-ELEC-004, sessions_ge: 2, last_sessions: 10}` | The rule fired in this session, and in enough sessions counting back over `last_sessions` |
| `all`, `any` | `all: [...]` | Every, or at least one, nested predicate holds |

Event kinds: `dtc`, `readiness`, `freeze_frame`, `mode06`, `comm_error`, `adapter_reset`, `disconnect`, `reconnected`,
`invalid_value`, `engine_started`, `engine_stopped`, `collector_crash`. The loader does **not** check event names, so a typo never fires.

### Code patterns

A `dtc` pattern may use only capital letters and digits found in codes, `[...]`, `(...)` and `|`, for example `P0217|P1299` or `P030[0-8]`. It may start with
`(?!P1000)` to leave that code out, and end with `{4}`, as in `[PCBU][0-9A-F]{4}`. Anything else is refused, because a general regular expression could
freeze the app.

## Skipped is not passed

A rule is skipped when it is disabled, its engine does not match, or the vehicle does not support a signal it needs (alternatives
inside `any` are optional). The reason is stored in the session summary under `rules_skipped`. Never show a skipped rule as healthy.

## Sources

`rules/sources.yaml` maps a key to `{title, url, accessed}`. Only add a source you have opened and read.

## Trying a rule

`POST /api/rules/test` takes `{"yaml": "...", "session": "S-000001"}`. It checks the format and runs the rule over that recording
without saving anything. YAML aliases (`*name`) are refused. Recurrence rules get a format check only, and `suppressed_by` is ignored. Then follow
[CONTRIBUTING.md](../CONTRIBUTING.md#add-a-detection-rule).
