"""Connection wizard, backend only: 15 steps worked out from what the database and the port list already show.

Nothing here talks to an adapter. It reads the latest session (capabilities, events, end reason), `queries.latest()`
and the port list, and says in plain words which step is done, which one is stuck and what to do next. Starting and
stopping use the existing endpoints (`POST /api/hardware/start`, `POST /api/session/stop`); the "parked" confirmation
is the `confirm_parked` flag of the start request and the wizard cannot give it for the owner.
"""
from __future__ import annotations

from .adapters import FTDI_VID, clean
from .queries import FAILED_ENDS, Queries
from .store import REAL_VEHICLE, public_id

HEALTHY_NEEDED = 3  # HANDOFF.md: three or more healthy sessions before baseline rules can work
OK_ENDS = {"completed", "stopped", "engine_off_battery_saver"}
SIM_NOTICE = "simulated: this proves the software path, not your truck"
PARKED = ("Do this parked: outdoors or in an open garage, handbrake on, gearbox in Park or Neutral, key ON, engine OFF "
          "for the first run. Never use it while driving.")
# Vehicle-side failures: the adapter works but the truck is not answering.
TRUCK_QUIRKS = {"unable_to_connect", "bus_error", "no_data", "no_vehicle_power", "data_error", "buffer_full"}
PROTOCOL_QUIRKS = {"no_pwm", "searching", "auto_protocol", "bus_init", "wrong_protocol"}

BLOCKED = {  # quirk -> (what happened, what to do), plain English
    "port_busy": ("Another program has the COM port.", ("Close FORScan and any other scan tool (fully, not minimised) "
                  "and a second RangerDanger window, then start again.")),
    "port_missing": ("The port was not found.", "Plug the adapter in, check the port list again and pick the port."),
    "no_adapter": ("Nothing sensible answered on the port.", ("Check the adapter light, try a USB 2.0 port or hub, close "
                   "other programs, unplug and replug it, then start again.")),
    "echo_mismatch": ("The adapter did not repeat requests back correctly, so nothing was sent to the truck.",
                      "Unplug and replug the adapter and try again. If it repeats, this adapter is not safe to use."),
    "unsupported_command": ("The adapter refused a setup command it must accept.", "Do not use this adapter on the truck."),
    "no_pwm": ("The adapter did not accept J1850 PWM, the protocol this truck uses.", ("Do not use it on this truck. "
               "Use an adapter that lists J1850 PWM, or ask the seller; keep the return window open.")),
    "searching": ("The adapter began searching protocols by itself, which is never allowed here.",
                  "Unplug the adapter for 10 seconds and try again. If it repeats, do not use it on the truck."),
    "auto_protocol": ("The adapter is in automatic protocol mode, which is never allowed here.",
                      "Unplug and replug it. If it repeats, a previous program left it set to Auto; do not use it on the truck."),
    "bus_init": ("The adapter tried to start another protocol.", "Unplug and replug it. If it repeats, do not use it on the truck."),
    "wrong_protocol": ("The adapter reports a protocol other than J1850 PWM.", "Do not use it on this truck until it reports J1850 PWM."),
    "unable_to_connect": ("The adapter works but the truck did not answer.", ("Check the key is ON, the adapter is fully seated "
                          "and the voltage reading is near 12 V. If every request is unanswered, the adapter may lack J1850 PWM.")),
    "no_data": ("The truck answered nothing.", ("Check the key is ON and the adapter is fully seated. If it still "
                "answers nothing with good voltage, the adapter may lack J1850 PWM wiring.")),
    "bus_error": ("The adapter reported a bus error.", "Check the key is ON and the adapter is fully seated."),
    "no_vehicle_power": ("The adapter sees almost no voltage from the truck.", "Seat the adapter in the OBD port and turn the key ON."),
}


def _step(sid: str, title: str, status: str, detail: str, next_action: str | None, evidence: dict | None = None,
          endpoint: str | None = None) -> dict:
    return {"id": sid, "title": title, "status": status, "plain_english_detail": detail, "next_action": next_action,
            "evidence": evidence or {}, "endpoint": endpoint, "simulated": False}


def vehicle_state(running: bool, rpm: dict | None) -> dict:
    """disconnected | key_on_engine_off | engine_running | unknown, from RPM only. Voltage never decides this."""
    if not running:
        return {"state": "disconnected", "detail": "No session is running.", "rpm": None}
    if not rpm or rpm.get("validity") != "valid" or rpm.get("value") is None:
        return {"state": "unknown", "detail": "No fresh RPM answer, so the engine state is unknown.", "rpm": None}
    v = rpm["value"]
    if v == 0:
        return {"state": "key_on_engine_off", "detail": "RPM answered 0.", "rpm": v}
    if v > 400:
        return {"state": "engine_running", "detail": "RPM is above 400.", "rpm": v}
    return {"state": "unknown", "detail": f"RPM is {v:g}: cranking or unsteady, so the state is not decided.", "rpm": v}


def _events(q: Queries, session: int, *kinds: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {k: [] for k in kinds}
    for e in q.s.rows(f"SELECT kind, data FROM events WHERE session=? AND kind IN ({','.join('?' * len(kinds))}) "
                      "ORDER BY t", session, *kinds):
        out[e["kind"]].append(e["data"])
    return out


def _failure_step(reason: str | None, quirks: set[str], connected: bool) -> int | None:
    """Which step the last session was stuck on, from its end reason and logged quirks."""
    if reason is None or reason not in FAILED_ENDS:
        return None
    if quirks & {"port_busy", "port_missing"} and not connected:
        return 2
    if reason == "adapter_unsafe":
        return 7 if quirks & PROTOCOL_QUIRKS else 3
    if reason == "never_connected":
        return 6 if quirks & TRUCK_QUIRKS else 3
    return 12  # connected once, then lost (vehicle_stopped_answering, error, interrupted)


def build(q: Queries, ports: list[dict], running: bool, vehicle_id: str | None = None) -> dict:
    vid = vehicle_id or REAL_VEHICLE
    vehicle = q.vehicle(vid)
    s = q.s.one("SELECT n, status, synthetic, summary, capabilities FROM sessions WHERE vehicle_id=? "
                "ORDER BY started_at DESC, n DESC LIMIT 1", vid)
    caps = (s or {}).get("capabilities") or {}
    summary = (s or {}).get("summary") or {}
    ev = _events(q, s["n"], "adapter_quirk", "adapter_identity", "dtc", "readiness", "freeze_frame",
                                  "parked_confirmed") if s else {}
    quirks = {d["quirk"] for d in ev.get("adapter_quirk", [])}
    adapter = caps.get("adapter") or (ev["adapter_identity"][-1] if ev.get("adapter_identity") else None)
    connected = bool(caps.get("adapter"))
    running = running and bool(s) and s["status"] == "running"
    reason = None if running or not s else summary.get("end_reason")
    sim = bool(s and s["synthetic"]) or bool(adapter and adapter.get("simulated")) or bool(vehicle["synthetic"])
    fail = _failure_step(reason, quirks, connected)
    latest = q.latest(vid)
    state = vehicle_state(running, latest["signals"].get("rpm"))
    record = q.vehicle_record(vid)
    ports = [{k: (clean(p.get(k), 120) if isinstance(p.get(k), str) else p.get(k)) for k in
              ("port", "description", "manufacturer", "vid", "pid", "likely_adapter", "kind")} for p in ports[:10]]
    ftdi = [p for p in ports if p["vid"] == FTDI_VID]
    steps: list[dict] = []
    add = steps.append

    # 1 and 2: the port list. The driver itself cannot be checked from here.
    if sim:
        add(_step("driver", "Windows driver check", "unavailable", "No adapter is involved, so there is no driver to check.", None))
    else:
        add(_step("driver", "Windows driver check", "done" if (ftdi or connected) else "needs_hardware",
                  "RangerDanger cannot check the driver itself. It only sees whether a serial port with the USB "
                  "maker code 0403 (FTDI, the chip in the vLinker FS USB and OBDLink EX) shows up. It never installs "
                  "anything. In Device Manager, look under Ports (COM & LPT) for 'USB Serial Port (COMn)' and under "
                  "Universal Serial Bus controllers for 'USB Serial Converter'. A yellow warning mark means the driver is missing.",
                  None if ftdi or connected else "Plug the adapter into a USB 2.0 port (or a USB 2.0 hub), wait ten "
                  "seconds, then reload this page.", {"ports_with_vid_0403": len(ftdi)}))
    if fail == 2:
        what, todo = BLOCKED[next(k for k in ("port_busy", "port_missing") if k in quirks)]
        add(_step("port", "Find the COM port", "blocked", what, todo, {"end_reason": reason}, "GET /api/hardware/ports"))
    elif sim:
        add(_step("port", "Find the COM port", "unavailable", "No adapter is involved, so there is no COM port.", None))
    else:
        many = len(ports) > 1
        add(_step("port", "Find the COM port", "done" if ports and not many else "pending" if many else "needs_hardware",
                  ("Several serial ports were found. The most likely adapter is listed first, but pick the one that "
                   "appears when you plug the adapter in. " if many else "")
                  + "FORScan or other programs may hold the port; close them before starting.",
                  "Choose the port, then start a session." if ports else "Plug the adapter in and reload.",
                  {"ports": ports}, "GET /api/hardware/ports"))

    # 3: identity
    if adapter:
        fw = adapter.get("firmware") or {}
        warn = bool(adapter.get("cautions"))
        add(_step("adapter", "Identify the adapter and its firmware",
                  "blocked" if fail == 3 else "done",
                  f"{adapter.get('profile_name')}: identity '{adapter.get('identity_confidence')}'. {fw.get('note', '')} "
                  f"{adapter.get('genuine_clone_note', '')}",
                  (fw.get("check_with") and f"Check the firmware with {fw['check_with']}; this program never flashes.")
                  or ("Read the cautions before driving on it." if warn else None),
                  {k: adapter.get(k) for k in ("profile_id", "identity_confidence", "confirmed_by", "banner", "at1",
                                               "usb", "firmware", "cautions", "unverified")}))
    elif fail == 3:
        what, todo = BLOCKED[next((k for k in ("no_adapter", "echo_mismatch", "unsupported_command") if k in quirks), "no_adapter")]
        add(_step("adapter", "Identify the adapter and its firmware", "blocked", what, todo, {"end_reason": reason}))
    else:
        add(_step("adapter", "Identify the adapter and its firmware", "pending",
                  "The adapter is identified from what it prints (ATZ/ATI, AT@1 and STI) when a session starts.", None))

    # 4: profile
    ov = record["overlay"]
    add(_step("profile", "Select the saved Ranger profile", "unavailable" if sim else "done",
              f"Profile {vehicle['profile']} (public, generic). Engine: {vehicle['engine']}. Owner file: {ov['status']}. "
              "Owner-reported facts are not measurements; live discovery overrides them. "
              f"Verified on a real vehicle: {'yes' if record['verified_on_vehicle'] else 'no'}.",
              "Choose the engine in Settings if it still says unconfirmed." if vehicle["engine"] == "unconfirmed" else None,
              {"profile": vehicle["profile"], "engine": vehicle["engine"], "overlay": ov["status"],
               "overlay_example": ov["example"], "verified_on_vehicle": record["verified_on_vehicle"]},
              f"GET /api/vehicles/{vid}/record"))

    # 5: parked. Done only when a live session was started through the API with the confirmation (it records the event).
    confirmed = bool(ev.get("parked_confirmed")) and not sim
    add(_step("parked", "Confirm the vehicle is parked safely", "done" if confirmed else "pending",
              "Starting a live session needs the explicit confirmation that the vehicle is parked. This page cannot "
              "give it for you. " + PARKED
              + (" A live session was started with that confirmation." if confirmed else "")
              + (" simulated: the demo does not ask for the parked confirmation; a real session will." if sim else ""),
              None if confirmed else "Tick 'The vehicle is parked' when you press Start.",
              {"confirmation_required_by_server": True, "confirmed_for_last_session": confirmed},
              "POST /api/hardware/start"))

    # 6: connection, 7: protocol
    ad = caps.get("adapter") or {}
    if connected:
        add(_step("connect", "Establish a read-only connection", "done",
                  "The truck answered the first read-only request. Only read requests are allowed to leave this program.",
                  None, {"session": s["n"], "link": ad.get("link"), "atrv_v": ad.get("atrv_v")}))
    elif fail == 6:
        what, todo = BLOCKED[next(k for k in ("unable_to_connect", "no_data", "no_vehicle_power", "bus_error") if k in quirks)]
        add(_step("connect", "Establish a read-only connection", "blocked", what, todo, {"end_reason": reason}))
    else:
        add(_step("connect", "Establish a read-only connection", "pending",
                  "Waits for the previous steps." if not running else "The session is starting.",
                  None if running else "Start a live session (parked, key ON)." if not sim else "Start a simulated session.",
                  {}, "POST /api/hardware/start"))
    if connected:
        ok = ad.get("protocol_number") == "1"
        add(_step("protocol", "Discover the active protocol", "done" if ok else "blocked",
                  f"The adapter reports protocol {ad.get('protocol_number')} ({ad.get('protocol_name') or 'no name'}). "
                  "J1850 PWM is ELM protocol 1, the one this truck uses.",
                  None if ok else "Stop: this is not J1850 PWM.", {"protocol_number": ad.get("protocol_number"),
                                                                   "protocol_name": ad.get("protocol_name")}))
    elif fail == 7:
        what, todo = BLOCKED[next(k for k in ("no_pwm", "wrong_protocol", "searching", "auto_protocol", "bus_init") if k in quirks)]
        add(_step("protocol", "Discover the active protocol", "blocked", f"{what} This is the gating check for the "
                  "adapter.", todo, {"end_reason": reason, "quirks": sorted(quirks & PROTOCOL_QUIRKS)}))
    else:
        add(_step("protocol", "Discover the active protocol", "pending", "ATDP and ATDPN must report J1850 PWM "
                  "(protocol 1). Anything else, or Auto, stops the session.", None))

    # 8 to 11: what the PCM answered
    svc = caps.get("services") or {}
    pids = caps.get("pids") or []
    mods = caps.get("modules") or []
    add(_step("pids", "Discover supported PIDs", "done" if pids else "pending",
              f"{len(pids)} Mode 01 PIDs reported as supported." if pids else "Read when the connection is made.",
              None, {"count": len(pids), "pids": pids[:64]}))
    dtc = ev.get("dtc", [])[-1:] or [None]
    if svc.get("stored_codes") == "no_answer" and connected:
        add(_step("codes", "Read stored and pending trouble codes", "unavailable",
                  "The truck did not answer the code request. That is not the same as no codes.",
                  "Try again with the key ON.", {"services": {k: svc.get(k) for k in ("stored_codes", "pending_codes")}}))
    else:
        add(_step("codes", "Read stored and pending trouble codes", "done" if dtc[0] else "pending",
                  (f"Stored: {', '.join(dtc[0]['stored']) or 'none'}. Pending: {', '.join(dtc[0]['pending']) or 'none'}."
                   if dtc[0] else "Read once the session is polling."), None,
                  {"stored": dtc[0]["stored"], "pending": dtc[0]["pending"]} if dtc[0] else {}))
    ready = ev.get("readiness", [])[-1:]
    frames = ev.get("freeze_frame", [])
    ff = svc.get("freeze_frame")
    add(_step("freeze_readiness", "Freeze frame and readiness", "done" if ready else "pending",
              ("Readiness monitors were read. " if ready else "Readiness is read once the session is polling. ")
              + (f"A freeze frame was recorded ({frames[-1]['code']})." if frames else
                 "No freeze frame was recorded." if ff == "supported" else
                 "The truck did not answer the freeze-frame request, which is not the same as none stored."
                 if ff == "no_answer" else ""),
              None, {"readiness_read": bool(ready), "freeze_frame_service": ff, "freeze_frames": len(frames),
                     "monitors": ready[-1]["monitors"] if ready else None}))
    other = [m for m in mods if m.get("address") != "10"]
    pcm = next((m for m in mods if m.get("address") == "10"), None)
    unreachable = [m["name"] for m in (vehicle.get("profile_data") or {}).get("modules", [])
                   if m.get("reachable") == "not_in_this_release"]
    add(_step("modules", "Module discovery", "done" if pcm else "pending",
              ("The PCM (address 10) answered. " if pcm else "Waiting for an answer from the PCM. ")
              + (f"{len(other)} other address(es) answered the standard requests. " if other else "")
              + "Only standard read requests are used, so every other module (" + ", ".join(unreachable[:6]) + ") "
              "is not reachable in this release, per the profile.",
              None, {"answered": mods, "not_reachable_in_this_release": unreachable}))

    # 12: baseline
    healthy = q.s.one("SELECT COUNT(*) n FROM sessions WHERE vehicle_id=? AND status='finished' AND synthetic=? "
                      "AND json_extract(summary,'$.detections')=0 AND json_extract(summary,'$.end_reason') IN "
                      "('completed','stopped','engine_off_battery_saver')", vid, int(vehicle["synthetic"]))["n"]
    if fail == 12:
        add(_step("baseline", "Record a baseline session", "blocked", "The connection was lost during the session. "
                  f"Reason: {reason}.", "Check the cable, key and adapter, then record again.", {"healthy_sessions": healthy}))
    else:
        add(_step("baseline", "Record a baseline session", "done" if healthy >= HEALTHY_NEEDED else "pending",
                  f"{healthy} of {HEALTHY_NEEDED} healthy sessions recorded. Rules that compare against your own truck "
                  "need at least two healthy sessions with a warm idle; three or more is better.",
                  "Record another session when the engine is warm and idling." if healthy < HEALTHY_NEEDED else None,
                  {"healthy_sessions": healthy, "needed": HEALTHY_NEEDED}, "POST /api/hardware/start"))

    # 13: coverage, never conflating the four states
    sig = latest["signals"]
    cov = {"supported": [], "unsupported": [], "unknown_support": [], "no_data": [], "stale": [], "valid": []}
    for name, x in sig.items():
        cov["supported" if x["support"] == "supported" else "unsupported" if x["support"] == "unsupported"
            else "unknown_support"].append(name)
        if x["validity"] in ("no_data", "stale", "valid"):
            cov[x["validity"]].append(name)
    add(_step("coverage", "Telemetry coverage and unavailable signals", "done" if connected else "pending",
              f"{len(cov['valid'])} signals have fresh data, {len(cov['stale'])} are stale, {len(cov['no_data'])} have no data "
              f"yet and {len(cov['unsupported'])} are unsupported by this truck. These are four different things.",
              None, {"counts": {k: len(v) for k, v in cov.items()}, "unsupported": cov["unsupported"][:40],
                     "stale": cov["stale"][:40]}, f"GET /api/vehicles/{vid}/latest"))

    # 14, 15
    last = q.s.one("SELECT n FROM sessions WHERE vehicle_id=? AND status='finished' ORDER BY started_at DESC, n DESC LIMIT 1", vid)
    sid = public_id("sessions", last["n"]) if last else None
    add(_step("report", "First health report", "pending",
              "A report is built from recorded data only." if sid else "Record a session first.",
              f"Open the report for {sid}." if sid else None, {"session": sid},
              f"GET /api/report?vehicle_id={vid}&session={sid}" if sid else None))
    if running:
        add(_step("disconnect", "Safe disconnect", "pending", "Stop the session here before unplugging the adapter. "
                  "Turning the key off should also end it by itself once the truck stops answering "
                  "(unverified on a real truck).", "Stop the session.", {}, "POST /api/session/stop"))
    else:
        done = bool(reason in OK_ENDS)
        add(_step("disconnect", "Safe disconnect", "done" if done else "pending",
                  f"The last session ended: {reason}. It is safe to unplug the adapter." if done else
                  "Nothing to disconnect yet. At the end, stop the session here before unplugging the adapter; "
                  "turning the key off should also end it (unverified on a real truck).", None, {"end_reason": reason}))

    # the first step that is not done becomes the current one; later steps stay pending
    current = None
    for st in steps:
        if st["status"] in ("done", "unavailable"):
            continue
        current = st["id"]
        if st["status"] == "pending":
            st["status"] = "current"
        break
    for st in steps:
        st["simulated"] = sim
        if sim:
            st["plain_english_detail"] = f"{SIM_NOTICE}. {st['plain_english_detail']}"
    ident = None
    if adapter:
        ident = {k: adapter.get(k) for k in ("profile_id", "profile_name", "identity_confidence", "banner", "firmware",
                                             "cautions", "simulated", "atrv_v")}
    return {"vehicle_id": vid, "simulated": sim, "simulated_notice": SIM_NOTICE if sim else None,
            "parked_banner": PARKED, "vehicle_state": state, "read_only": True,
            "session": {"running": running, "end_reason": reason, "id": public_id("sessions", s["n"])} if s else None,
            "adapter": ident, "current_step": current, "steps": steps}
