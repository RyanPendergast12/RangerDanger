"""The PowerShell scripts: they parse, and doctor, start/stop and backup/restore work on Windows."""
import json
import os
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from rangerdanger.store import SIM_VEHICLE, Store

SCRIPTS = Path(__file__).parents[1] / "scripts"
PORT = 8441
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell scripts")


def powershell(*args: str, data: Path | None = None) -> subprocess.CompletedProcess:
    env = os.environ | {"RANGERDANGER_PORT": str(PORT)}
    if data:
        env["RANGERDANGER_DATA"] = str(data)
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", *args],
                          env=env, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL,
                          check=False)


def script(name: str, *args: str, data: Path) -> subprocess.CompletedProcess:
    return powershell("-File", str(SCRIPTS / name), *args, data=data)


def value(store: Store) -> int:
    return store.settings()["retention_days"]


def test_every_script_parses_and_is_ascii():
    paths = sorted(SCRIPTS.glob("*.ps1"))
    assert len(paths) >= 10
    for p in paths:
        assert p.read_bytes().isascii(), p.name
    listed = ",".join(f"'{p}'" for p in paths)
    out = powershell("-Command", f"foreach ($f in {listed}) {{ $e = $null; [void][Management.Automation.Language.Parser]"
                                 "::ParseFile($f, [ref]$null, [ref]$e); $e | ForEach-Object { \"$f $_\" } }")
    assert out.returncode == 0 and not out.stdout.strip(), out.stdout + out.stderr


def test_doctor_only_lists_models(tmp_path):
    calls = []

    class Fake(BaseHTTPRequestHandler):
        def do_GET(self):
            calls.append(f"GET {self.path}")
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"data": [{"id": "fake-model"}]}).encode())

        def do_POST(self):
            calls.append(f"POST {self.path}")
            self.send_error(405)

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", 0), Fake) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        store = Store(tmp_path / "rangerdanger.db")
        store.save_settings({"ai_base_url": f"http://127.0.0.1:{srv.server_port}/v1"})
        out = script("doctor.ps1", data=tmp_path)
        assert out.returncode == 0, out.stdout + out.stderr
        assert "writable" in out.stdout and "turned off" in out.stdout
        assert calls == []  # AI is off, so nothing is contacted
        store.save_settings({"ai_enabled": True})
        out = script("doctor.ps1", data=tmp_path)
        srv.shutdown()
    assert "fake-model" in out.stdout
    assert calls == ["GET /v1/models"]


def test_backup_and_restore_round_trip(tmp_path):
    data = tmp_path / "with space"
    data.mkdir()
    store = Store(data / "rangerdanger.db")
    store.save_settings({"retention_days": 111})
    out = script("backup.ps1", data=data)  # works while the database is open
    assert out.returncode == 0, out.stderr
    (backup,) = (data / "backups").glob("rangerdanger-*.db")
    store.save_settings({"retention_days": 222})

    out = script("restore.ps1", "-File", str(backup), data=data)
    assert out.returncode == 1 and "in use" in out.stderr
    assert value(store) == 222
    store.db.close()

    junk = tmp_path / "junk.db"
    junk.write_text("not a database")
    assert script("restore.ps1", "-File", str(junk), data=data).returncode == 1

    out = script("restore.ps1", "-File", str(backup), data=data)
    assert out.returncode == 0, out.stderr
    assert value(Store(data / "rangerdanger.db")) == 111
    (safety,) = (data / "backups").glob("before-restore-*.db")
    assert value(Store(safety)) == 222


def test_start_and_stop_demo(tmp_path):
    store = Store(tmp_path / "rangerdanger.db")  # an existing synthetic session skips the slow history seeding
    store.insert("sessions", vehicle_id=SIM_VEHICLE, started_at="2026-01-01T00:00:00+00:00", status="finished",
                 synthetic=1)
    store.db.close()
    assert "Unknown scenario" in script("start-demo.ps1", "-Scenario", "nope", data=tmp_path).stderr
    try:
        out = script("start-demo.ps1", "-Scenario", "healthy_idle", "-NoBrowser", data=tmp_path)
        assert out.returncode == 0, out.stdout + out.stderr
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/status", timeout=5) as r:
            assert json.load(r)["synthetic"] is True
        assert "already running" in script("start-demo.ps1", "-NoBrowser", data=tmp_path).stdout
    finally:
        out = script("stop.ps1", data=tmp_path)
    assert "RangerDanger stopped" in out.stdout
    with pytest.raises(OSError):
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/status", timeout=2)
