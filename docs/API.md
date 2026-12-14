# Local API

The server listens on `http://127.0.0.1:8420` only (`RANGERDANGER_PORT` changes the port). There is no login: it answers
only its own origin, so other websites and pages on other localhost ports are refused, but **any program running on this computer can use it**.
Machine-readable reference: `/openapi.json`.

Ids look like `S-000001` (session), `DET-` (detection), `EV-` (evidence), `INV-` (investigation), `MNT-` and `REM-`.
Vehicles are `ranger-2004` (real) and `sim-ranger` (synthetic). Errors are `{"detail": ...}`: 403 not local, 404 not found, 409 busy, 413 too large, 422 invalid,
502 adapter problem.

| Area | Endpoints |
|---|---|
| Status | `GET /api/status` |
| Vehicles | `GET /api/vehicles`, `GET` and `PATCH /api/vehicles/{id}`, `DELETE /api/vehicles/{id}/data?confirm={id}`, `POST /api/identify` (the VIN is not stored) |
| Per vehicle | `GET /api/vehicles/{id}/` + `overview`, `capabilities`, `latest`, `codes`, `trends`, `freeze-frame`, `readiness`, `ghosts`, `maintenance`, `before-after?date=YYYY-MM-DD` |
| Sessions | `GET /api/sessions`, `GET /api/sessions/compare?a=&b=`, `GET` and `DELETE /api/sessions/{id}`, and under it `telemetry`, `imports`, `quality`, `frames`, `export.csv`, `export.json` |
| Recording | `GET /api/simulator/scenarios`, `POST /api/simulator/start`, `POST /api/simulator/seed-history`, `GET /api/hardware/ports`, `POST /api/hardware/start`, `POST /api/session/stop` |
| Findings | `GET /api/detections`, `GET /api/detections/{id}`, `POST /api/detections/{id}/status`, `GET /api/investigations`, `GET /api/investigations/{id}`, `POST /api/investigations/{id}/status` |
| Rules | `GET /api/rules`, `GET /api/rule-sources`, `POST /api/rules/test` ([format](RULES.md)) |
| Maintenance | `POST /api/maintenance`, `POST /api/reminders`, `DELETE /api/maintenance/{id}`, `DELETE /api/reminders/{id}` |
| Fuel | `POST /api/fillups`, `DELETE /api/fillups/{id}`, `GET /api/vehicles/{id}/fuel?a=YYYY-MM&b=YYYY-MM` (local record keeping, see [FUEL-TRACKING.md](FUEL-TRACKING.md)) |
| Reports and AI | `GET /api/report?vehicle_id=&fmt=html`, `md` or `json`, `GET /api/ai/status`, `POST /api/ai/ask`, `GET /api/knowledge?query=` |
| Admin | `GET` and `PATCH /api/settings`, `POST /api/retention/apply`, `GET /api/audit`, `POST /api/backup` |
| Live stream | WebSocket `/api/ws`. Message types: `hello`, `connected`, `telemetry`, `event`, `detection`, `session_end`. Clients only listen |

- `POST /api/hardware/start` needs `"confirm_parked": true` and a port such as `COM5`. Only one session runs at a time.
- No endpoint accepts an OBD or adapter command.
- `GET /api/sessions/{id}/imports` lists external fast-logger recordings attached to a session (provenance only; import is CLI-only,
  see [LOGGER-IMPORT.md](LOGGER-IMPORT.md)). `telemetry` accepts the signal `logger_voltage`: its series has `external: true`,
  `imports`, `aligned` and `synthetic`, and `t` is session time (it can be negative). `points` is 10 to 20000. `export.json` includes
  `logger_imports` metadata; neither export contains the raw logger rows.
- `synthetic` marks simulator data. Exports carry it too; keep it when you process them.
- A finished session has an `end_reason` in its summary: `completed`, `stopped`, `vehicle_stopped_answering` (it answered, then went quiet),
  `never_connected`, `engine_off_battery_saver` (engine off for 10 minutes), `interrupted` (the app did not close properly) or `error`.
- Deleting vehicle data does not delete earlier backups.
- `rangerdanger serve` exits with code 3 when the port is already in use.
- The API is not stable before 1.0.

## Connection wizard, vehicle record, adapter identity and new end reasons

- `GET /api/wizard?vehicle_id=` (default: the running session's vehicle, else `ranger-2004`) returns `{vehicle_id, simulated,
  simulated_notice, parked_banner, vehicle_state: {state, detail, rpm}, read_only, session: {id, running, end_reason} | null,
  adapter, current_step, steps}`. `steps` has 15 entries, each `{id, title, status, plain_english_detail, next_action,
  evidence, endpoint, simulated}`. `status` is `done`, `current`, `pending`, `blocked`, `needs_hardware` or `unavailable`.
  `vehicle_state.state` is `disconnected`, `key_on_engine_off`, `engine_running` or `unknown`, decided by RPM only, never by voltage.
  It is read-only: it starts nothing. Start and stop use `POST /api/hardware/start` (which needs `confirm_parked: true`; the wizard
  cannot give it) and `POST /api/session/stop`.
- `GET /api/vehicles/{id}/record` is the read-only vehicle record: `{vehicle_id, synthetic, label, verified_on_vehicle, overlay:
  {status, message, example}, evidence_classes, fields: [{key, label, value, evidence, source, example?}]}`. `evidence` is one of
  `MEASURED`, `OWNER-REPORTED`, `MANUFACTURER-CONFIRMED`, `AUTHORITATIVE-RESEARCH`, `COMMUNITY-REPORTED`, `UNVERIFIED-ASSUMPTION`.
  `verified_on_vehicle` becomes true only when a real, non-simulated session measured something. The optional owner file
  `data/vehicle-local/ranger.yaml` appears here (and as `owner_context` on an investigation) and nowhere else. The simulated
  vehicle never shows it. A file with a 17-character VIN-like string is refused, and the message never repeats the string.
- Adapter identity is recorded in the session capabilities as `capabilities.adapter`: `profile_id` (`vgate_vlinker_fs_usb`,
  `obdlink_ex`, `generic_elm327`, `simulator`, `unknown`), `profile_name`, `identity_confidence` (`banner match` or `unknown`),
  `confirmed_by`, `banner`, `at1`, `sti`, `usb {vid, pid}` (hint only), `supports_stn`, `quirks`, `firmware {version, determinable,
  minimum_known, meets_minimum, note, check_with}`, `genuine_clone_note`, `cautions`, `unverified`, `simulated`, `protocol_number`,
  `protocol_name`, `atrv_v`. `GET /api/status` carries a short `adapter` object for the running session. All text is device-supplied,
  untrusted and capped at 60 characters.
- `GET /api/vehicles/{id}/latest`: `validity` is `valid`, `stale` or `no_data`; `support` is separate. Age is measured against the
  session's elapsed time, so a dead adapter goes stale. A session that ended badly marks every signal that has a value `stale` and
  adds `end_reason` to the signal and to the response.
- New `end_reason` values: `adapter_unsafe` (the adapter searched, reported automatic or a non-PWM protocol, refused J1850 PWM or a
  required setup command; never retried) and `port_busy` (another program holds the COM port; never retried). The dashboard map of end
  reasons must learn both.
- Event `adapter_quirk`: payload `{quirk, request, explanation}`; `explanation` is fixed wording, never adapter text. One per quirk and
  request per connection. Event `adapter_identity` carries the identity object above, sent before the protocol check so it survives a
  failed connection.

## Playbooks, guided checks, knowledge and AI answers (read-only)

- `GET /api/playbooks`: `[{id, title, category, opens_investigation, summary}]`. `id` is the playbook category (`electrical`,
  `fuel_expenditure`, ...). `fuel_expenditure` has `opens_investigation: false`: no rule opens it.
- `GET /api/playbooks/{id}`: `{id, title, category, needs_signals, cannot_show[], safety[], ranking_note, hypotheses: [{id, title,
  verify: [{kind, text}]}]}`. `kind` is `RECORDS`, `OBD`, `MANUAL`, `WOULD ARGUE AGAINST` or `OTHER`. No scores are shown.
- `GET /api/vehicles/{vid}/guided/{topic}` (`electrical` or `fuel`): `{vehicle_id, topic, synthetic, labels[], playbook (as above, each
  hypothesis also has `uses[]` naming the snapshot sections it relies on), grounding {session, end_reason, signals {valid, stale,
  no_data, unsupported, unknown_support}, adapter_quirks[]}, snapshot, missing_evidence[], next_checks: [{order, kind, text}],
  verdict: null, verdict_note}`. `kind` is `MANUAL`, `RECORD`, `IMPORT`, `SHOP` or `SAFETY`. The electrical snapshot holds recent
  sessions' voltage summaries, `adapter_voltage_state`, logger imports (each with a `label`: aligned or NOT ALIGNED, SYNTHETIC or
  real), battery-related maintenance records and `owner_reported` (labelled OWNER-REPORTED, local only). The fuel snapshot holds the
  fuel summary, the spend split, recent session trims and coolant, and the codes read. There is never a verdict.
- `GET /api/knowledge?query=`: each card now also has `kind` (`card`, `dtc`, `playbook`, `document`), `evidence_class`, `cited_sources[]`,
  `applies_to`, `limits`, `vehicle_specific` and `notes[]`. Show `notes` with the card ("pattern to check, not a diagnosis"; "check by
  VIN locally").
- `GET /api/sessions/compare`: adds `sessions {a, b}` (synthetic, end_reason, logger_imports) and `warnings[]`.
- `GET /api/report`: adds `include_private=false`. Reports gain Data origin, Telemetry coverage, Adapter, External logger recordings,
  Fuel log, and (vehicle and investigation reports) Missing evidence and Suggested next checks. The owner overlay appears only with
  `include_private=true`, labelled OWNER-REPORTED.
- `POST /api/ai/ask`: adds `caution`, `diagnosis_note`, `safety[]` (the playbook's fixed text), `knowledge[]` (the cards the model
  was given) and, on each entry of `unsupported_claims`, `label: "no evidence yet"`.
