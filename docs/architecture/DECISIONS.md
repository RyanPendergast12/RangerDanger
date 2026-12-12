# Architecture decisions

Short records of what was chosen and why. All were accepted in December 2026. Change one by adding a new entry that replaces it.

## 1. One Python package

**Context.** The first plan had eleven packages. **Decision.** One package, `rangerdanger`, with modules for each step.
**Why.** One maintainer, one process, one release. Separate packages would add versioning work and no isolation that matters.
**Cost.** Boundaries depend on review and tests, above all the rule that only `GuardedTransport` holds an adapter link.

## 2. SQLite only

**Decision.** One SQLite file in WAL mode. No time-series database, broker or server. **Why.** One vehicle at a few samples per second is small, the
app must work offline, and backup is one file. **Cost.** One shared connection behind a lock; not suited to fleets or many writers.

## 3. J1850 PWM first

**Context.** Ford documents show the 2004 Ranger's engine computer (PCM) as the only module on J1850 PWM, and the only one documented to answer generic
OBD-II. The CAN pins are live but lead only to the instrument cluster. **Decision.** Ask for protocol 1 first with `ATTP1`, which does not store the choice in
the adapter (adapter memory is switched off first). There is no fallback to automatic search, see 10. **Cost.** CAN vehicles are not a goal yet. Not confirmed on a truck.

## 4. No python-OBD

**Decision.** A small transport of our own on `pyserial`. **Why.** python-OBD is GPL-2.0, has clear-codes built in, and offers no place to enforce an
allowlist. The permissive alternative, py-obdii, had open bugs that lose fault codes on J1850. **Cost.** We maintain our own parser and have fewer
real vehicles behind it. Details: [UPSTREAM-REPOSITORIES.md](../research/UPSTREAM-REPOSITORIES.md).

## 5. A read-only allowlist with no override

**Decision.** Every command passes `safety.check`, which refuses anything not listed, in one place just above the port. No "expert mode".
**Why.** A blocklist fails open, and an override becomes the normal path. UI confirmations do not bind an API client or a model.
**Cost.** RangerDanger cannot clear codes or run tests. Use another tool for that. New read requests need a reviewed code change.

## 6. Mode `$22` excluded

**Context.** Ford's manufacturer-specific reads could show more, but the header, scaling and supported ids for this truck are unverified.
**Decision.** Not in this release; nor are the ISO 9141 modules (ABS, airbag, 4WD, junction box). Airbag traffic stays out permanently.
**Why.** A guessed definition gives wrong readings, and the allowlist stays small enough to check by hand. **Cost.** No Ford-specific live data.

## 7. Rules in YAML

**Decision.** Rules, playbooks and knowledge are YAML, checked by strict models. Every rule carries its sources, threshold basis and false positives.
**Why.** They can be reviewed and changed without Python, and shown to the user as they are. The form borrows from Sigma and Elastic rules.
**Cost.** A fixed set of conditions; a new kind of logic needs engine work. Format: [RULES.md](../RULES.md).

## 8. The simulator speaks adapter text

**Decision.** The simulator replaces the serial link and returns ELM327 text, including checksums, noise and dropouts. **Why.** Demos and tests then run the
real gate, parser, collector, rules and reports. **Cost.** It is a plausibility model written by the same project. Passing tests show that the software is
consistent, not that a truck behaves this way.

## 9. AI is optional

**Decision.** Findings, rankings and reports come from rules. A model may only explain them, through any OpenAI-compatible endpoint, off by default and
local by default. **Why.** The app must work offline, and a model's answer is not evidence. Claims must cite supplied evidence ids, and
the model has no route to the vehicle. **Cost.** Explanations without a model are plainer.

## 10. Echo stays on, and nothing is released unverified

**Context.** The allowlist checks what is sent, not what the adapter receives. If bytes are lost, for example during a voltage dip, `0104` (engine load)
could arrive as `04` (clear codes). **Decision.** An adapter acts only on a carriage return, so each request is typed without it, the echo is compared, and
only an exact match is released. Otherwise the port is closed. `ATE0` is not on the allowlist. A bare carriage return is never sent, because it repeats the
last command. The one exception is the first `ATZ`, since echo may be off; no shortened form of it is a vehicle request.
**Also.** `ATTP0` (automatic protocol search) was removed: it could transmit on the ISO 9141 line shared by airbag and ABS, and on the cluster's CAN bus.
**Cost.** One extra wait per request, unmeasured on real adapters. A truck that does not answer on J1850 PWM gets an error, not a search.
Source: [security review](../research/agents/09-security.md), SEC-01 and SEC-03.
