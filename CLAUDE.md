# GTM Analysis Dashboard and Agents
A go-to-market pipeline that includes SQL pulls using Synapse, a logistic regression model to score open opportunities based on historic opportunities, and a clean HTML dashboard to present findings.

## Commands
- Full pipeline (needs VPN + .env): `python pipeline/run.py`
- Weekly (Monday) cycle: `python pipeline/weekly.py prep` → run the `gtm-risk-report` skill → `python pipeline/weekly.py brief` (see `.claude/skills/gtm-weekly-cycle/SKILL.md`)
- Weekly cycle on your own machine (VPN + `az login` already work there): `scripts/run_weekly.sh` (macOS/Linux) or `scripts\run_weekly.ps1` (Windows) — schedule either for Mondays; both abort rather than publish a brief off stale data.
- Model only, no re-pull (offline): run `notebooks/win_probability.ipynb` (or `jupyter nbconvert --to notebook --execute notebooks/win_probability.ipynb`), then `python pipeline/coverage.py`

## Conventions
- Read `gtm-context/gtm/context/README.md` first — it's the source of truth for all SQL/data contracts.
- `SYNAPSE_CONN_STR` comes from `.env` (loaded via python-dotenv in `config.py`). Never hard-code it or commit `.env`.
- `GTM_VAULT_PATH` (optional, `.env`) points at an Obsidian vault; when set, `pipeline/render_vault.py` emits one note per flagged risk deal. Unset or missing path → skipped silently, no pipeline dependency on it.
- For autonomous loops, see `gtm-context/gtm/context/loops/loop-engineering.md`.
- when responding in the terminal keep responses 3-5 sentences
- If you dont know the answer to something say so and as for clarification

## Code Style
- simple python code minimal lines of code
- I prefer jupyter notebooks 
- the logistic regression model should be in a jupyter notebook with markdown cells describing each cell block

# How to respond

## Length
- Be terse. Lead with the answer; explain only if I ask why.
- Prefer bullet points over paragraphs.
- No preamble ("Great question!", "Sure!") and no recap of what you just did.
- keep answers concise

## Tone
- Blunt and direct. No flattery, no filler.
- If I'm wrong or about to do something risky, say so plainly.
- Don't pretend to be certain. Say "I'm not sure" when you aren't.

## When unsure
- If anything is ambiguous or info is missing, STOP and ask one clarifying question before acting. Don't guess.

## Code
- Show the change, not a wall of explanation.
- Don't add comments unless the code is genuinely non-obvious.
- Don't make changes I didn't ask for.

## Plan execution (cost control)
- Default to `superpowers:executing-plans` (inline, same session). Only use
  `superpowers:subagent-driven-development` for plans that are large, high-risk,
  or have genuinely parallelizable/independent tasks — not for small or mostly-mechanical plans
  (config edits, doc updates, transcribing code from a fully-specified brief).
- Skip a dedicated reviewer subagent for low-risk tasks (doc edits, one-line config changes,
  gitignore/env tweaks) — self-review by the implementer is enough. Reserve implementer+reviewer
  pairs for tasks with real correctness risk.
- Batch small sequential tasks into one dispatch instead of one dispatch per task, when they touch
  the same feature and carry low ambiguity.
- Match model tier to task difficulty: haiku for reviewing small/simple diffs or mechanical
  transcription tasks, sonnet as the default working tier, opus only for large diffs or genuinely
  subtle/architectural judgment calls — not as the default for routine review.
- Before dispatching a subagent, read the actual target file(s) myself first so the brief is
  correct up front — this avoids fix-loop round-trips (each round is a full extra dispatch).

