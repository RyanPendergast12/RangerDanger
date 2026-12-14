"""Command line entry point. The PowerShell scripts are thin wrappers around this."""
from __future__ import annotations

import argparse
import json
import re
import socket
import sys
import threading
import webbrowser

from . import __version__, config
from .store import Store, public_id


def _port_in_use() -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((config.HOST, config.PORT)) == 0


def _logger(store: Store, a: argparse.Namespace) -> int:
    """Exit codes: 0 done, 2 the input was refused (nothing written), 3 this file is already imported."""
    from . import logger_import as li
    from .queries import Queries
    from .store import parse_id
    for stream in (sys.stdout, sys.stderr):  # a device name must never crash the program after the commit
        stream.reconfigure(errors="replace")
    try:
        if a.action == "import":
            r = li.import_csv(store, a.file, a.session, offset_s=a.offset, device=a.device, channel=a.channel,
                              time_unit=a.time_unit, voltage_unit=a.voltage_unit, dry_run=a.dry_run)
            first = "Dry run, nothing written" if a.dry_run else f"Imported as {public_id('imports', r['import_id'])}"
            print(f"{first}: {r['file_name']} -> {r['session_id']} ({'SYNTHETIC' if r['synthetic'] else 'real'} session)")
            print(f"  {r['samples']} samples, {r['rate_hz']:.0f} Hz, logger time {r['t_src_first']:g} to "
                  f"{r['t_src_last']:g} s, device {r['device']}, channel {r['channel']} ({r['unit_original']})")
            print(f"  offset {r['offset_s']:g} s: {'aligned (set by you)' if r['aligned'] else 'NOT ALIGNED'}")
            for w in r["warnings"]:
                print(f"  warning: {w}")
        elif a.action == "list":
            q = Queries(store)
            ids = [public_id("sessions", r["n"]) for r in store.rows("SELECT n FROM sessions ORDER BY n")]
            for sid in [a.session] if a.session else ids:
                for r in q.imports(sid):
                    print(f"{r['id']}  {r['session']}  {r['file_name']}  {r['samples']} samples  {r['rate_hz']:.0f} Hz  "
                          f"offset {r['offset_s']:g} s  {'aligned' if r['aligned'] else 'NOT ALIGNED'}  "
                          f"{'SYNTHETIC' if r['synthetic'] else 'real'}")
        elif a.action == "realign":
            r = li.realign(store, parse_id("imports", a.import_id), a.offset)
            print(f"Offset of {a.import_id} set to {r['offset_s']:g} s. Samples are unchanged.")
        else:
            r = li.remove_import(store, parse_id("imports", a.import_id))
            print(f"Removed {a.import_id} ({r['removed_rows']} samples).")
    except li.DuplicateImport as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 3
    except (li.ImportRejected, KeyError) as exc:
        print(f"Refused: {str(exc).strip(chr(39) + chr(34))}", file=sys.stderr)
        return 2
    return 0


def _valid_port(name: str) -> bool:
    """COMn on Windows; /dev/tty* elsewhere. Anything else could be a path or a device the user did not mean."""
    if sys.platform == "win32":
        return re.fullmatch(r"COM\d{1,3}", name) is not None
    return re.fullmatch(r"/dev/tty[A-Za-z0-9_.-]{1,30}", name) is not None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="rangerdanger", description="Read-only automotive intelligence platform")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve", help="start the dashboard")
    serve.add_argument("--demo", metavar="SCENARIO", nargs="?", const="intermittent_electrical",
                       help="also start a simulated session")
    serve.add_argument("--live", metavar="PORT", help="also connect to the adapter on this port")
    serve.add_argument("--confirm-parked", action="store_true",
                       help="required with --live: states that the truck is parked, outdoors or with the door open")
    serve.add_argument("--speed", type=float, default=1)
    serve.add_argument("--no-browser", action="store_true")
    sim = sub.add_parser("simulate", help="run a scenario as fast as possible and print its findings")
    sim.add_argument("scenario")
    sim.add_argument("--seed", type=int, default=1)
    sub.add_parser("ports", help="list serial ports")
    sub.add_parser("mcp", help="run the MCP server on stdio")
    sub.add_parser("seed-history", help="create two weeks of synthetic history")
    sub.add_parser("backup", help="back up the database")
    lg = sub.add_parser("logger", help="import a recording from a separate fast voltage logger").add_subparsers(
        dest="action", required=True)
    imp = lg.add_parser("import", help="validate and import a CSV, aligned to a stored session")
    imp.add_argument("file")
    imp.add_argument("--session", required=True, help="for example S-000001")
    imp.add_argument("--offset", type=float, metavar="SECONDS", help="logger time 0 as seconds into the session")
    imp.add_argument("--device", help="what recorded it, for example 'PicoScope 2204A'")
    imp.add_argument("--channel", help="column name when the file has several")
    imp.add_argument("--time-unit", choices=["s", "ms", "us", "ns"])
    imp.add_argument("--voltage-unit", choices=["v", "mv", "uv"])
    imp.add_argument("--dry-run", action="store_true", help="check everything, write nothing")
    lst = lg.add_parser("list", help="list imports")
    lst.add_argument("--session")
    ral = lg.add_parser("realign", help="change the offset of an import (metadata only)")
    ral.add_argument("import_id")
    ral.add_argument("--offset", type=float, required=True, metavar="SECONDS")
    rem = lg.add_parser("remove", help="delete an import and its samples")
    rem.add_argument("import_id")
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

    if a.cmd == "serve" and a.live:  # checked before anything is opened or any server is started
        if not a.confirm_parked:
            print("--live needs --confirm-parked: the truck must be parked, in Park with the brake on, outdoors or "
                  "with the garage door open. Nothing was started.", file=sys.stderr)
            return 2
        if not _valid_port(a.live):
            print("--live needs a serial port name such as COM5. Nothing was started.", file=sys.stderr)
            return 2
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
    if a.cmd == "logger":
        return _logger(store, a)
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
