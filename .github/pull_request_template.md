## What and why

## How it was checked

<!-- Say what you ran. "Simulator only" is a fine answer; do not imply a real-vehicle test that did not happen. -->

- [ ] `scripts\test.ps1` (or `uv run ruff check src tests` and `uv run pytest`) passes
- [ ] Tested on: simulator only / adapter without a vehicle / real vehicle (say which)
- [ ] No VIN, recording, database, log, personal path or secret is included
- [ ] New thresholds and facts cite a source, or are labelled as judgement
- [ ] If `safety.py`, the serial link or the collector changed: explain below why nothing new can be written to the vehicle
