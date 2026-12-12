# 09. Security and vehicle safety review

Reviewed 2026-12-12 on `feat/platform`. Other agents were editing the tree at the time, so line numbers may drift. Nothing was run on hardware. Proof is in `tests/test_security.py`.

**Basis** says how a finding was established. *Test*: reproduced by a test with the simulator or a fake serial port. *Datasheet*: stated in the [ELM327 datasheet](https://www.elmelectronics.com/wp-content/uploads/2016/07/ELM327DS.pdf). *Reading*: found by reading code or text, not reproduced.

## Status

All findings SEC-01 to SEC-19 were fixed on 2026-12-12, and the tests below now run as ordinary regression tests. The table describes the code as it was reviewed. The fixes have not been tried on hardware: the echo check in SEC-01 needs a first run with the real adapter.

## Findings

| ID | Severity | Where | Scenario | Fix | Basis |
|---|---|---|---|---|---|
| SEC-01 | High (unlikely, serious) | `links/serial_link.py:49` | The gate checks what is sent, not what the adapter receives. If the adapter reboots or loses bytes while a request arrives, `0104` (engine load, polled every cycle) can arrive as `04`, which clears codes. `0108`, `0110`, `0111` and `0114` shorten to other services, and `ATE0` to `E0`. Voltage dips are what this tool is meant to record | Verify the echo before the carriage return. See "SEC-01 fix" | Test with a fake adapter. Not seen on hardware |
| SEC-02 | High, **fixed during the review** | `collector.py` `connect` | With the key off, each reconnect counted as a success, so polling and protocol searches never ended | Already fixed. `test_key_off_ends_the_session` guards it | Reading of the earlier code; the test passes now |
| SEC-03 | High | `collector.py:96`, `safety.py:19` | If `0100` fails on PWM, `ATTP0` searches every protocol. That can transmit on the ISO 9141 line (airbag, ABS, 4WD, junction box) and the cluster CAN bus. It also repeats on each reconnect after key-off. PROTOCOL-ANALYSIS section 3 says not to search, and section 6 says to keep airbag traffic out permanently. On ISO protocols the adapter also sends a wakeup message every 3 s by itself | Remove `ATTP0` from the allowlist and the fallback from `connect`. Raise `LinkError("The truck did not answer on J1850 PWM. Check that the key is ON.")` | Test that it is sent; datasheet for the effect |
| SEC-04 | Medium | `collector.py` `_track_engine`, `_poll` | The 10-minute battery limit starts only when RPM reads 400 or less. If RPM is unsupported or stops answering, it never starts | Set `engine_off_since` to now when polling starts if it is `None`. Clear it only on RPM above 400, and restart it when RPM has been missing for 30 s. Also consider stopping below about 11.8 V with the engine off | Test |
| SEC-05 | Medium | `links/serial_link.py:49` | `SerialLink("COM5").exchange("04", 2)` works. Only convention keeps callers behind `GuardedTransport` | Call `command = check(command)` first in `exchange` | Test |
| SEC-06 | Medium | `detection/rules.py:83`, `:181` | A pasted rule can freeze the whole process, including the stop button. A regex of repeated `.?` blocked it for over 10 s on a five-character code. An 837-byte YAML file with aliases took 6.5 s, and each extra level multiplies that by about 8 to 10 | Restrict `dtc` patterns and refuse YAML aliases. See "SEC-06 fix" | Test |
| SEC-07 | Medium | `collector.py` `connect`, `_discover`, `run` | (a) Stop is ignored during connection and discovery. (b) Errors other than `LinkError` and `ProtocolError`, such as a locked database, leave the port open until garbage collection. (c) A support bitmap that is not 4 bytes crashes the session | (a) Check `self.stop` in `_ask` and end the run with reason `stopped`. (b) Call `_close()` in an outer `finally`. (c) Turn that `ValueError` into a `ProtocolError("malformed")` | Test |
| SEC-08 | Medium | `api/app.py:144` | A page on any other localhost port passes the origin check. It can read the live WebSocket and send body-less POSTs (stop, backup, retention). Cross-site GETs carry no `Origin` and also pass, though the page cannot read the reply | Require `origin == f"http://{host}"`. Refuse `/api/` requests whose `Sec-Fetch-Site` is `cross-site`. If the Vite dev server needs access, allow its exact origin through an environment variable | Test for the HTTP checks; the WebSocket uses the same function |
| SEC-09 | Medium | `api/app.py` `FastAPI(...)` | `/docs` loads Swagger scripts from a CDN, without CSP or integrity hashes, on the API's own origin. This also breaks "offline-first" | Pass `docs_url=None, redoc_url=None` and drop the CSP exception | Test |
| SEC-10 | Low | `api/app.py:232`, `:322`, `:409`, `:425`; `queries.py` | A negative `limit` returns every row. Request bodies have no size limit. A huge session number returns 500 | Use `Query(ge=1, le=500)` and clamp in `Queries` for MCP callers. Return 413 above 1 MB, counting streamed bytes as well as `Content-Length` | Test |
| SEC-11 | Medium | `api/app.py:77` `ReminderIn`, `MaintenanceIn` | A reminder with last date `2026-02-30`, or a huge interval, is accepted. After that the maintenance page fails on every load. An impossible maintenance date likewise breaks AI answers, because `context` now passes it to `before_after` | Use `datetime.date` fields, stored with `.isoformat()`, and `interval_days` with `le=36500` | Test for reminders; reading for maintenance dates |
| SEC-12 | Low | `collector.py:86` | `ATTP1` can save the protocol to the adapter's EEPROM when its memory function is on, which is set by a pin. The code comment says it cannot | Add `ATM0` to the allowlist and send it after `ATZ`, before `ATTP1` | Test that it is missing; datasheet for the effect |
| SEC-13 | Medium | `ai/assistant.py:39`, `:153`, `:238`, `:259` | (a) `uncertainty` skips the unsafe-advice filter. (b) The filter misses "clearing the codes", longer phrases, line breaks, "unplug the airbag" and "while you drive". (c) Any text shaped like `EV-999999` counts as known evidence, including a maintenance note or the model's own rejected tool argument. (d) Tag stripping can be undone: `</da</data>ta>` becomes `</data>`, and tool results are not stripped at all | See "SEC-13 fix" | Test |
| SEC-14 | Low | `ai/assistant.py:82` | With remote AI allowed, an `http://` address sends the API key and vehicle notes unencrypted | Require `https` unless the address is loopback | Test |
| SEC-15 | Low | `reports.py:91`, `:101`, `:103` | Titles, notes and resolutions enter Markdown reports as raw HTML, links and remote images | Escape `&`, `<`, `[`, `]` and backslash, and flatten line breaks, for every kind of section | Test |
| SEC-16 | Medium | `playbooks/electrical.yaml`, `fuel_air.yaml`, `oxygen_sensor.yaml`, `idle.yaml` | Some checks need a running engine, but the safety list does not mention exhaust gas or moving parts. The idle playbook says a stall removes steering assistance but not brake assistance | Add: "Run the engine only outdoors: exhaust contains carbon monoxide. Keep hands, hair and clothing away from belts and the fan." Add brake assistance to the idle note | Test for the first three; reading for idle |
| SEC-17 | Low | `store.py:164` | "Delete vehicle data" leaves old backups in place, and deleted text can still be read from the database file | Set `PRAGMA secure_delete=ON`, checkpoint the WAL after a wipe, and tell the user that backups remain | Reproduced by script for the database file; reading for backups |
| SEC-18 | Low | `pipeline.py:213`, `cli.py` | Starting a second `serve` marks the first one's live session "interrupted" before it fails to bind the port | Check that the port is free before calling `create_app` | Reading |
| SEC-19 | Low | `links/serial_link.py` constructor | On Linux two processes can open the same port and mix their bytes, which is another way to reach SEC-01 | Pass `exclusive=True` to `serial.Serial` | Reading |

### SEC-01 fix

The adapter runs nothing until it receives a carriage return, so:

1. Write the command without `\r`.
2. Read the echo and compare it with the command.
3. Send `\r` only on an exact match. Otherwise close the port and raise `LinkError`.

Details that matter:

- Echo must stay on, so remove `ATE0` from `_init_adapter`.
- Another app may have left echo off. Probe with `ATZ` without the echo check: every shortened form of it is invalid, and it turns echo back on. Verify every command after that.
- Try the probe twice per baud rate, because noise from a wrong rate can spoil the first one.
- Never send a bare `\r` to clear the buffer. The datasheet says it repeats the last command, which could be another app's `04`.
- `FakeSerial` in `tests/test_collector.py` must echo before the carriage return.

A prototype refused every shortened form of eight requests on the fake adapter. Measure the added delay on Bluetooth.

### SEC-06 fix

```python
DTC_RX = r"(\(\?!P1000\))?[PCBU0-9A-F\[\]()|-]{1,120}(\{4\})?"
if not re.fullmatch(DTC_RX, v) or re.search(r"\(\||\|\||\|\)|\(\)", v):
    raise ValueError("a code pattern may use only letters, digits, [...], (...) and |")
re.compile(v)

# in parse_rule
if any(isinstance(t, yaml.AliasToken) for t in yaml.scan(text)):
    raise ValueError("YAML aliases are not allowed")
```

All 13 patterns in the shipped rules pass this check.

### SEC-13 fix

- Filter `uncertainty` the same way as `summary`.
- Compile the filter with `re.DOTALL`, allow word endings (`clear(ing|ed)?`, `bypass(ing)?`), widen the gap to about 60 characters, and add unplug, disconnect, pull, "while you drive", hot radiator cap in either order, and closed garage. It will still miss wordings, so keep the fixed safety text visible beside every AI answer.
- Replace every `<` in the data and in tool results with `\u003c` instead of stripping tags.
- Build the known ids from the `id` fields of evidence rows that were supplied, never from text. Accept only ids whose session belongs to the vehicle in question, and none from refused tool calls.

A valid id shows only that the evidence exists, not that it supports the claim.

## Checked and found sound

| Area | Result |
|---|---|
| Command gate | All one-byte and two-byte requests, and three-byte requests ending in `00`, were tried. Only services 01, 02, 03, 06, 07, 09 and 0A pass. Control characters, Unicode digits, bare CR, reply-count digits and adapter write commands are refused |
| Bus load | One request at a time, never closer than 20 ms, 100 ms by default. A failing signal is retried every 30 s |
| Battery, normal case | Polling stops 10 minutes after RPM reads zero, and after six failed connections in a row |
| DNS rebinding | Foreign `Host` and `Origin` values, including `null`, are refused for HTTP and WebSocket. Non-JSON bodies are refused |
| SQL, paths, CSV | Values are bound and table names come from code. Traversal attempts found nothing. CSV export holds no user text, so formula injection does not apply |
| HTML report | User text is escaped |
| AI network access | Off by default. Remote hosts are refused unless allowed, redirects are not followed and proxy variables are ignored. A search of about 400,000 odd URLs found no case where the loopback check and `httpx` disagreed |
| AI and MCP reach | Neither has a tool that talks to an adapter, and the MCP server does not load the serial driver. MCP can write synthetic sessions only |
| VIN | Only the masked form is stored. The full VIN was not found in the database or a backup |
| Shared database | Two writers on one file both finished without errors. This used two connections in one process |
| Playbook advice | No step suggests clearing codes, defeating safety or emissions systems, or testing while driving |

An MCP client may be a cloud service. If so, whatever it reads, including maintenance notes and the masked VIN, leaves the computer. The README should say this.

## Dependencies

`uv run pip-audit` reported no known vulnerabilities on 2026-12-12. It skipped only `rangerdanger` itself, which is not on PyPI. `uv.lock` resolves 74 packages, and every third-party one comes from PyPI.

## Not covered

Real adapters, Bluetooth byte loss, Linux, and the dashboard code, which did not exist yet.
