# Install on Windows

Nothing here has been tested on a real truck. The demo needs no hardware.

## 1. Programs you need

| Program | Version | Get it |
|---|---|---|
| Python | 3.12 or newer | `uv python install 3.12`, or python.org |
| [uv](https://docs.astral.sh/uv/) | current | `winget install --id astral-sh.uv -e` |
| [Node.js](https://nodejs.org/) | 20.19, 22.12 or newer | `winget install --id OpenJS.NodeJS.LTS -e` |
| Git | any | Or use GitHub's "Download ZIP" |

Open a new PowerShell window after installing them.

## 2. Set up

```powershell
git clone https://github.com/RyanPendergast12/RangerDanger.git
cd RangerDanger
scripts\setup.ps1
scripts\doctor.ps1
```

`setup.ps1` installs packages and builds the dashboard inside this folder (`.venv`, `data\cache`, `apps\dashboard`). It installs no
drivers or programs and changes no Windows settings. Run it again after every update.

**"Running scripts is disabled on this system"**: the scripts do not change your policy. You can allow a single run, which changes nothing permanently:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

If you downloaded the ZIP, read the scripts and then run `Unblock-File scripts\*.ps1`.

## 3. Try the demo

```powershell
scripts\start-demo.ps1
scripts\stop.ps1
```

The first start creates two weeks of synthetic history. Choose a fault with `-Scenario overheating`, speed it up with `-Speed 10`.

## 4. Connect a truck

Read [the hardware guide](HARDWARE-BUYING-GUIDE.md) first, including its safety steps. Then, parked and ventilated:

```powershell
scripts\start-live.ps1 -Port COM5
```

It asks you to confirm before it connects. Run `scripts\stop.ps1` before you unplug the adapter.

## Scripts

| Script | Purpose |
|---|---|
| `setup.ps1 [-SkipDashboard]` | Install dependencies, build the dashboard |
| `doctor.ps1 [-CheckAi]` | Check everything. Opens no COM port |
| `start-demo.ps1 [-Scenario] [-Speed] [-NoBrowser]` | Simulated truck |
| `start-live.ps1 -Port COMx [-ConfirmParked] [-NoBrowser]` | Real adapter, read-only |
| `stop.ps1` | Stop the server those two started, and nothing else |
| `backup.ps1` | Copy the database to `data\backups`. Works while running |
| `restore.ps1 -File <backup>` | Replace the database, after copying the current one. Refuses while it is in use |
| `start-mcp.ps1` | [MCP server](MCP.md) for AI clients |
| `test.ps1 [-SkipDashboard] [-EndToEnd]` | Lint and tests |

## Settings and data

| Environment variable | Default |
|---|---|
| `RANGERDANGER_PORT` | `8420` |
| `RANGERDANGER_DATA` | `data` in this folder |
| `RANGERDANGER_AI_KEY` | None. Only for AI providers that need a key |

Set them in PowerShell, for example `$env:RANGERDANGER_PORT = 8500`. A `.env` file is not read. Everything else is in the dashboard's settings.

All recordings are in `data`, which Git ignores. Logs are in `data\run\server.log`. To uninstall, run `scripts\stop.ps1` and delete the folder.

## Linux and macOS

`uv sync` and `uv run rangerdanger serve` should work, and CI is set up to run the Python tests on Ubuntu. The scripts are for Windows only,
and no adapter has been tried on any system.
