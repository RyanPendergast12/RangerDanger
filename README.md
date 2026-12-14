# RangerDanger

Offline, strictly read-only vehicle diagnostics that work like a security monitoring console: it records telemetry,
detects abnormal behaviour with explainable rules, and opens investigations with evidence for and against each cause.
The first vehicle is a 2004 Ford Ranger Edge 4x4.

> **Status: the software works end to end with a simulator. It has never been connected to a real truck.**

![Command center, showing simulated data](assets/screenshots/command-center.png)

## Try it (Windows, no hardware needed)

You need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 22.12 or newer.

```powershell
git clone https://github.com/RyanPendergast12/RangerDanger
cd RangerDanger
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\start-demo.ps1
```

The dashboard opens at http://127.0.0.1:8420 with two weeks of synthetic history and a simulated electrical fault in
progress. Stop it with `scripts\stop.ps1`. Details are in [docs/INSTALL.md](docs/INSTALL.md).

## What it does

- **Detects**: 42 rules with sources, known false positives and tests. [Rule format](docs/RULES.md)
- **Investigates**: ranked hypotheses that cite evidence, what contradicts them, what is missing, and safe next checks
- **Hunts intermittent faults**: compares sessions, startups, and the time before and after a repair
- **Replays and exports** every recording, and writes reports as HTML, Markdown or JSON
- **Explains**, optionally, with a local AI model. Everything else works without one
- **Serves tools** to Claude Code and other MCP clients. [Setup](docs/MCP.md)

| Investigation | Ghost hunter |
|---|---|
| ![Investigation](assets/screenshots/investigation.png) | ![Ghost hunter](assets/screenshots/ghost-hunter.png) |

## Connecting a truck

Read the [hardware guide](docs/HARDWARE-BUYING-GUIDE.md) and the [first-connection guide](docs/FIRST-CONNECTION.md) first. Then, parked and outdoors:

```powershell
scripts\doctor.ps1                 # lists COM ports
scripts\start-live.ps1 -Port COM5
```

## Safety and privacy

- Every request passes one allowlist and is checked against the adapter's echo before it runs. Clearing codes,
  actuator tests, flashing and custom messages cannot be sent.
- The AI assistant and the MCP server have no way to reach the vehicle.
- The server answers only this computer. VINs are masked before they are stored.
- An MCP client may be a cloud service. Whatever it reads, including your maintenance notes, then leaves your computer.

Scores rank possibilities. They are not a diagnosis. Never use the dashboard while driving.
See [SECURITY.md](SECURITY.md) and [known limitations](docs/research/KNOWN-LIMITATIONS.md).

Licensed under [Apache-2.0](LICENSE). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).
