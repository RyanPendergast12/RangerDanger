# Roadmap

There are no dates. A phase is done when its exit test passes.

| Phase | Goal | Done when | Status |
|---|---|---|---|
| 0. Research | Know the truck, protocol, adapters and existing projects | Findings are published with sources | Done, from documents only |
| 1. Simulated platform | The whole chain works without hardware | Demo, dashboard, rules, MCP, scripts and CI pass | Done against the simulator (CI passed on pull request 1) |
| 2. First connection | Read a parked 2004 Ranger | Protocol, supported PIDs, codes and reply times are recorded and compared with the profile | Software ready (wizard, adapter profile, quirk rehearsal, first-connection guide), all in simulation. Waiting for the Vgate vLinker FS USB, whose J1850 PWM support is probable but unconfirmed |
| 3. Real recordings | Trust the rules on this truck | Healthy idle and drives raise no false findings, adapter voltage is checked with a meter, baselines exist | Not started |
| 4. Electrical fault work | Help with intermittent no-starts | Fast cranking-voltage recordings from a separate logger can be imported and lined up with a session | Import and alignment built and tested with synthetic traces only. No real logger file has been seen, so the real-file format is unconfirmed, and there is no cranking rule |
| 5. More vehicles | Support others with evidence | A second vehicle works from a profile and a compatibility report | Not started |

## First questions for phase 2

- Does the PCM answer with the expected headers, and which PIDs does it report?
- Do pending codes, Mode `$06` and the VIN request get answers?
- How fast are replies, and is the 100 ms gap right?
- What happens during cranking and after key-off?

## Not planned

Clearing codes, actuator tests, coding, flashing, custom messages, airbag traffic, cloud accounts and telemetry.

Undecided: Ford's Mode `$22` and the ISO 9141 modules (ABS, 4WD, junction box). Both are read services in principle, but no verified
definition for this truck was found.
