# Adapter quirks: what the software does and why

**Rehearsed against a simulation only. Real adapter behaviour is unverified.** Nothing here has touched a real
adapter, cable or truck. The fake adapter ([`simulator/fake_adapter.py`](../src/rangerdanger/simulator/fake_adapter.py))
encodes quirks that adapter documentation and owner reports describe; the real ones may differ in timing, wording and
order. The matrix lives in [`tests/test_quirks.py`](../tests/test_quirks.py).

Rules that hold in every row: nothing is sent, not even the `ATZ` probe's carriage return, unless the adapter's echo matched exactly and was not empty; a bare carriage return is never
sent; the protocol is forced with `ATTP1` and never searched; a missing answer is never shown as "fine".

| Quirk (fake scenario) | What the software does | Why |
|---|---|---|
| Late echo, beyond 1 s (`late_echo`) | Aborts that request, sends no carriage return, closes the port, reconnects with a new `ATZ`. At the start-up probe this ends the attempt with "No echo from the adapter. Unplug it for 10 seconds, plug it back in, and try again; another program such as FORScan may have left its settings changed." and the session ends `never_connected` after 6 tries | A late echo cannot be told from a lost character; releasing it could run a shortened request |
| Late echo inside 1 s (`late_echo_inside_limit`) | Works | The echo was verified in time |
| Missing echo (`missing_echo`) | Same as late echo. The program never sends `ATE0`, so another program left echo off | An unverified request is never released |
| Garbled or short echo (`garbled_echo`, `chars_lost_from_request`) | Same. The start-up `ATZ` probe is verified like any request: wrong or empty echo means no carriage return, even if a stub such as `04` is waiting in the adapter (`StubThenLostProbe` in the tests) | Prevents `0104` running as `04` |
| `SEARCHING...` (`searching_on_connect`, `searching_then_unable`) | **Ends the session at once** (`adapter_unsafe`), no reconnect, nothing more sent | See "Decisions" |
| `BUS INIT: ERROR` / `BUS INIT:...` (`bus_init_error`) | Same as `SEARCHING...` | Adapter is initialising an ISO line; forced J1850 PWM never does |
| `ATDPN` answers `A1` (`auto_protocol_reported`) | Same, and it is asked right after `ATTP1`, **before the first `0100`**, so an auto-mode adapter never has a request put on the bus | `A` means automatic mode; the old code removed the `A` |
| `BUFFER FULL` (`buffer_full`) | Request failed, `adapter_quirk` event, retried later; no value invented | A full buffer means lost replies |
| `LV RESET` (`lv_reset`) | Adapter set up again (`ATM0`, `ATL0`, `ATS1`, `ATH1`, `ATAT1`, `ATTP1`), events `adapter_reset` + `adapter_quirk` | The adapter forgot its settings |
| Stray banner mid-session: `ELM327 v1.5`, `vLinker...` (`banner_mid_session`, `vlinker_banner_mid_session`) | Treated as a restart: set up again | Banner means a reset |
| Banner or garbage bytes at open (`banner_on_open`, `vlinker_banner_on_open`, `garbage_on_open`) | Input is flushed before each request; works | Nothing was typed yet |
| Garbage ahead of an echo (`garbage_before_echo_once`) | Echo mismatch, abort, reconnect, recovers | Never guess where the echo starts |
| `NO DATA` / `?` for one PID (`no_data_pid`, `question_mark_pid`) | No sample; asked again only every 30 s after 5 failures; shown as `no_data` | Unsupported is not healthy |
| `UNABLE TO CONNECT`, `BUS ERROR`, `CAN ERROR` for `0100` (`unable_to_connect`, `bus_error`, `can_error`) | Up to 6 tries, then `never_connected`, with "check that the key is ON" | The truck may be off, or the adapter lacks PWM |
| Adapter without J1850 PWM (`no_pwm_question`, `no_pwm_no_data_for_everything`) | `ATTP1` answered `?`: stop (`adapter_unsafe`) before any OBD request. `NO DATA` for everything: 6 tries, `never_connected` | Without PWM the stored protocol could be used instead |
| `?` to `ATM0` or `ATH1` (`no_memory_off`) | Stop before any OBD request. `?` to `ATL0`/`ATS1`/`ATAT1`: carry on, event `unsupported_command` | Memory-off and headers are needed; the rest is cosmetic |
| `?` to `STI` on a non-STN adapter (`st_question_mark`, `st_ok_garbage`) | Not fatal and not success: `stn` is `null`, event `st_unsupported`. Only text starting `STN` counts as an STN identity | Vgate and clones answer `?` |
| Invalid hex, odd length, short, overlong frame (`invalid_hex`, `odd_length_reply`, `short_reply`, `overlong_reply`) | Dropped, `comm_error` / `invalid_value` | A damaged value must not become a reading |
| Endless data without `>` (`endless_reply_no_prompt`) | Port closed after 8192 bytes, reconnect | Bounded buffer |
| Fragmented replies, mid line or mid byte (`fragmented_*`) | Reassembled; same result as a clean run | Reads accumulate until `>` |
| Slow reply, inside the timeout (`slow_inside_timeout`) | Used | Within the 2 s request limit |
| Slow reply, beyond it (`slow_beyond_timeout`) | Port closed, reconnect, never resent. After 6 short-lived connections: `vehicle_stopped_answering` | A late reply could be taken for the next request |
| Missing `>` (`missing_prompt`) | Same as a timeout | |
| USB or Bluetooth lost mid-reply (`usb_unplugged_*`) | "Lost contact with the adapter ... Plug it back in". Port closed once, reconnect starts with `ATZ`, then full setup and `0100`, never the old request. `link_lost` / `port_missing` events | Plain words; no half-sent command |
| `rangerdanger serve --live PORT` without confirmation or with a bad port name: `serve --live` needs `--confirm-parked` and a port named `COMn` (Windows) or `/dev/tty*`; otherwise exit code 2 and nothing starts. `scripts\start-live.ps1` passes the flag after its own PARKED prompt | The API already required the confirmation |
| Cable pulled while a request is being typed (`usb_unplugged_while_typing`) | No carriage return follows; the stub stays in the adapter | See "Remaining risks" |
| Port held by FORScan or another program (`port_contention_*`) | One plain message ("COM9 is in use by another program ... Close it"), no other baud rates, no retry loop, `port_busy` | Only the user can fix it |
| Port missing (`port_missing`) | "COM9 was not found ... Plug it in"; retried (the user may plug it in) | |
| Adapter goes quiet, then returns (`quiet_then_returns`) | Timeout, reconnect, resumes. `reconnected` event | |
| Adapter goes quiet for good (`quiet_forever`) | 6 attempts, then `vehicle_stopped_answering`; under 271 s of simulated time | Bounded |

## Decisions

- **`SEARCHING...` is terminal.** The code forces `ATTP1` (J1850 PWM) and never starts a search; the research notes
  (PROTOCOL-ANALYSIS.md, DECISIONS.md section 10) say a search could transmit on the airbag/ABS line, but nothing in
  `docs/research` records what a real ELM327 prints. From the ELM327 data sheet as we understand it, `SEARCHING...` is
  printed only while it looks for a protocol, which a fixed protocol does not need. So seeing it means the adapter is
  not doing what we asked. `obd.clean_lines` used to strip it as noise and let `0100` succeed. The collector now checks
  the raw reply, stops, closes the port, and does not reconnect (each reconnect would repeat it). **Unverified:** if a
  real adapter prints `SEARCHING...` once with a fixed protocol, this will stop a working session; that fails safe and
  the log says why (`adapter_quirk` `searching`).
- **`ATTP1`, not `ATSP1`.** The code uses `ATTP1` (try, not stored); `ATSP` is not allowed.
- **`?` means "not supported", never success and never fatal** except for `ATTP1`, `ATM0` and `ATH1`, which are required.
  Only the exact word `?` counts; anything not `?` and not `OK` to a setup command is tolerated (the existing
  behaviour), because clones answer `OK` in many shapes.
- **Numbers.** Echo wait 1 s (probe 0.5 s); reply wait: request 2 s by default, `ATZ` 5 s, first `0100` 10 s, probe reply 2.5 s;
  at most 8192 bytes without `>`; 25 consecutive unusable answers end a connection; 5 reconnects (6 attempts) with 1,
  2, 4, 8 and 16 s pauses; a connection that polled for 60 s earns a fresh budget, so a flapping adapter cannot loop
  forever. Per attempt: 3 baud rates x 2 probes x 3 s = 18 s. Computed worst case for a session that never works: about
  6 x 40 s + 31 s = 271 s.

## Events

`adapter_quirk` goes into the session log and the live stream: `{"quirk": name, "request": "010C" | null, "explanation":
fixed English text}`. Once per quirk and request per connection. It never holds reply text. `comm_error` is unchanged.
End reasons added: `adapter_unsafe`, `port_busy`.

## Remaining risks (not solved)

- **Pending text in the adapter.** Aborting after a wrong echo leaves what was typed (`0104`, `ATZ`) in the adapter's
  line buffer; closing the port does not clear it. The next `ATZ` probe joins it (`00ATZ`, `ATZATZ`). The simulation
  answers `?`; a real ELM327 may differ. The probe now needs an exact, non-empty echo before its carriage return, so a
  waiting stub can no longer be completed by an `ATZ` whose characters were lost. What stays unproven is how a real
  adapter treats the joined line once the echo did match. An adapter whose echo is off cannot connect at all, by design.
- **Timing.** All times are simulated. A real adapter's `ATZ` takes about a second, Bluetooth adds latency, and the echo
  may be slower than 1 s on a slow link, which would make a healthy adapter fail. Measure on the bench first.
