# Agent instructions

Read [CLAUDE.md](CLAUDE.md) first; it applies to every coding agent.

The three rules that matter most:

1. Nothing reaches the adapter except through the allowlist in `src/rangerdanger/safety.py`, and it stays read-only. Echo stays on.
2. Never claim a real-vehicle test. So far there has been none.
3. Never commit a VIN, recording, database or secret. This repository is public.

Specialist prompts are in `.claude/agents/`, and step-by-step guides in `.claude/skills/`.
