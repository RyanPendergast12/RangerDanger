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
