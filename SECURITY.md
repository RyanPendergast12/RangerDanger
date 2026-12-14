# Security

## Report a problem privately

Use **Security > Report a vulnerability** on the
[repository page](https://github.com/RyanPendergast12/RangerDanger/security/advisories/new). If that button is missing, open an issue that says
only that you need a private contact, with no details. This is a hobby project: there is no guaranteed response time and no bounty. Only the
latest version is supported.

Please report as a security problem anything that:

- gets a command to a vehicle or adapter that the allowlist should refuse;
- lets another computer or website use the local API;
- leaks a VIN or sends vehicle data off the computer without consent;
- lets text from a vehicle, note or model cause an action.

If a vehicle behaves oddly while connected, stop the app, turn the key off and unplug the adapter first.

## What is protected, and how

| Threat | Defence | Limit |
|---|---|---|
| Writing to the vehicle: clearing codes, actuators, coding, flashing | One allowlist in `src/rangerdanger/safety.py`. No setting, API, rule, tool or model can bypass it. Rejected commands are audited. The serial link repeats the check, and releases a request only after the adapter has echoed it exactly, so lost bytes cannot turn one request into another | Not yet proven on a real vehicle. A faulty or cloned adapter could misbehave by itself |
| Disturbing the vehicle's network | One request at a time, a minimum gap between requests (100 ms by default), limited reconnects, polling stops after 10 minutes with the engine off. No automatic protocol search, which could transmit on the airbag and ABS line | Real bus behaviour is unmeasured |
| Other computers | The server binds to `127.0.0.1`; this cannot be configured | |
| Websites reaching the local API | Only the same origin is answered, so other localhost ports are refused too. No CORS, a content security policy, nothing loaded from other servers | |
| Other programs on this computer | None. The local API and the database have no password or encryption | Use a trusted computer and disk encryption |
| Prompt injection | The model returns text only. Its claims need real evidence ids, and unsafe advice is filtered | Filters can miss things. Treat AI text as a suggestion |
| Vulnerable or malicious dependencies | Lock files, `pip-audit`, `npm audit`, Dependabot, a secret scan in CI | |

Out of scope: someone with access to your Windows account, changed source code, and other tools connected to the same adapter.

The latest internal review is in [docs/research/agents/09-security.md](docs/research/agents/09-security.md). No outside review has been done.

## Privacy

- Everything is stored in `data`, on your computer. There is no account, telemetry or cloud service.
- A full VIN is never stored. Only a masked form is kept. The optional local owner file (`data/vehicle-local/ranger.yaml`) refuses anything shaped like a VIN, is ignored by git, is never sent to a non-local model, and is hidden from MCP results by default.
- AI is off by default and uses a local address. A remote provider must be allowed separately and must use `https`; then your question and the
  selected vehicle data go to that provider. An MCP client may be a cloud service: then whatever it reads, including maintenance notes and the masked VIN, leaves the
  computer.
- Sessions are kept for 365 days and raw messages for 30 days unless you change it. You can delete a session or all data for a
  vehicle. **That does not delete earlier backups**; remove those from `data\backups` yourself.
- Backups, exports and reports contain your data. Never attach a VIN, database, backup or raw recording to a public issue.
