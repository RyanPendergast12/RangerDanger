"""Command line entry point. The PowerShell scripts are thin wrappers around this."""
from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import webbrowser

from . import __version__, config
from .store import Store


def _port_in_use() -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((config.HOST, config.PORT)) == 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="rangerdanger", description="Read-only automotive intelligence platform")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="start the dashboard")
    serve.add_argument("--demo", metavar="SCENARIO", nargs="?", const="intermittent_electrical",
                       help="also start a simulated session")
    serve.add_argument("--live", metavar="PORT", help="also connect to the adapter on this port")
    serve.add_argument("--speed", type=float, default=1)
    serve.add_argument("--no-browser", action="store_true")
    sim = sub.add_parser("simulate", help="run a scenario as fast as possible and print its findings")
    sim.add_argument("scenario")
    sim.add_argument("--seed", type=int, default=1)
    sub.add_parser("ports", help="list serial ports")
    sub.add_parser("mcp", help="run the MCP server on stdio")
    sub.add_parser("seed-history", help="create two weeks of synthetic history")
    sub.add_parser("backup", help="back up the database")
    a = p.parse_args(argv)

    if a.cmd == "ports":
        from .links.serial_link import discover
        found = discover()
        print(json.dumps(found, indent=2) if found else "No serial ports found.")
        return 0
    if a.cmd == "mcp":
        from .mcp_server.server import main as mcp_main
        mcp_main()
        return 0

    if a.cmd == "serve" and _port_in_use():  # checked first: a second server would close the first one's session
        print(f"Port {config.PORT} is already in use. RangerDanger may already be running.", file=sys.stderr)
        return 3
    store = Store(config.db_path())
    if a.cmd == "backup":
        from .store import now_iso
        folder = config.DATA_DIR / "backups"
        folder.mkdir(exist_ok=True)
        dest = folder / f"rangerdanger-{now_iso()[:19].replace(':', '')}.db"
        store.backup(dest)
        print(dest)
        return 0
    if a.cmd in ("simulate", "seed-history"):
        from .pipeline import Runner
        from .queries import Queries
        runner = Runner(store, recover=False)
        if a.cmd == "seed-history":
            print("\n".join(runner.seed_history()))
            return 0
        from .simulator.scenarios import SCENARIOS
        if a.scenario not in SCENARIOS:
            print(f"Unknown scenario. Choose one of: {', '.join(SCENARIOS)}", file=sys.stderr)
            return 2
        s = runner.simulate(a.scenario, a.seed)
        print(f"{s.id} (synthetic)")
        for d in Queries(store).detections(session=s.id):
            print(f"  {d['rule_id']}  {d['severity']:<8} {d['title']}")
        return 0

    import uvicorn

    from .api.app import create_app
    app = create_app(store)
    if a.live:
        print("Connecting read-only. Keep the truck parked and ventilated.")
        app.state.runner.live(a.live)
    elif a.demo:
        app.state.runner.simulate(a.demo, speed=a.speed, background=True)
    url = f"http://{config.HOST}:{config.PORT}"
    print(f"RangerDanger {__version__} is at {url}  (Ctrl+C stops it)")
    if not (config.DASHBOARD_DIST / "index.html").exists():
        print("The dashboard is not built yet. Run scripts\\setup.ps1.", file=sys.stderr)
    if not a.no_browser:
        threading.Timer(1.5, webbrowser.open, (url,)).start()
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
