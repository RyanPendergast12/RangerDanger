"""Paths and settings. Everything is local; environment variables override defaults."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("RANGERDANGER_ROOT", Path(__file__).resolve().parents[2]))
DATA_DIR = Path(os.environ.get("RANGERDANGER_DATA", ROOT / "data"))
RULES_DIR = ROOT / "rules"
PLAYBOOK_DIR = ROOT / "playbooks"
KNOWLEDGE_DIR = ROOT / "knowledge"
PROFILE_DIR = ROOT / "vehicle-profiles"
DASHBOARD_DIST = ROOT / "apps" / "dashboard" / "dist"

HOST = "127.0.0.1"  # deliberately not configurable: the vehicle interface never leaves this machine
PORT = int(os.environ.get("RANGERDANGER_PORT", "8420"))

# User-editable settings, persisted in the database `settings` table.
DEFAULT_SETTINGS: dict = {
    "ai_enabled": False,
    "ai_base_url": "http://127.0.0.1:8087/v1",
    "ai_allow_remote": False,  # sending data off this computer is an explicit choice
    "ai_tools": False,  # let the model request extra read-only lookups
    "ai_model": "",  # empty = first model the endpoint lists
    "ai_context_chars": 16000,
    "ai_timeout_s": 120,
    "retention_days": 365,
    "raw_frame_retention_days": 30,
    "units": "metric",
    "min_request_interval_ms": 100,  # ELM327 data sheet advice for J1850
}


def db_path() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / "rangerdanger.db"
