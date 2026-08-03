# Task 3 report — redirect candidate JSON to output/data/<report>/

## Status
DONE

## Branch / commit
- Branch: `docs/output-slack-spec`
- Commit: `33c3f89e741a5a0bd9ba00de744848be7039904a`

## Changes made

### `.claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py`
- Docstring "Output:" line changed from `output/competitive_candidates.json` to
  `output/data/competitive/competitive_candidates.json`.
- Added `from publish_report import data_path` immediately after the existing
  `from pull_call_summaries import _serverless_conn_str` line (i.e. after the `sys.path.insert`
  and `from config import ...` lines had already run).
- Replaced `OUT = Path(OUTPUT) / 'competitive_candidates.json'` with
  `OUT = data_path('competitive', 'competitive_candidates.json')`.
- `OUTPUT` import from `config` left in place (still imported alongside other names); not chased
  as unrelated cleanup per brief.

### `.claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py`
- Docstring "Output:" line changed from
  `output/slip_candidates.json  (sorted geo -> NACV desc, capped per geo).` to
  `output/data/slip/slip_candidates.json  (sorted geo -> NACV desc, capped per geo).`
- Added `from publish_report import data_path` after the existing
  `from pull_call_summaries import _serverless_conn_str` import.
- Replaced `OUT = Path(OUTPUT) / 'slip_candidates.json'` with
  `OUT = data_path('slip', 'slip_candidates.json')`.
- `OUTPUT` import from `config` left in place; not chased as unrelated cleanup.

No other lines in either script were touched.

## Verify

1. Helper sanity check:
   ```
   python -c "import sys; sys.path.insert(0,'pipeline'); from publish_report import data_path; print(data_path('slip','slip_candidates.json'))"
   ```
   Output:
   ```
   C:\Users\SamRobinson\TRICENTIS\Strategic Analytics - Strategic Analytics\Sam Robinson\GTM Reporting SR\output\data\slip\slip_candidates.json
   ```
   Matches expected suffix `output\data\slip\slip_candidates.json`; the `data_path` call itself
   creates the directory (`d.mkdir(parents=True, exist_ok=True)`), so `output\data\slip\` now
   exists.

2. Compile check:
   ```
   python -m py_compile ".claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py" ".claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py"
   ```
   No output — both files compile cleanly.

## Commit details
Staged and committed only the two named files:
- `.claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py`
- `.claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py`

Commit message: `refactor(skills): write candidate JSON under output/data/<report>/`

## Concerns

1. **Repo root surprise**: `git rev-parse --show-toplevel` resolves to `C:/Users/SamRobinson`
   (the user's home directory is the git repo root), not the `GTM Reporting SR` project folder.
   Only a handful of files under this project path were previously tracked (e.g.
   `pipeline/publish_report.py`, `tests/test_publish_report.py`, one docs spec file) — the two
   target skill scripts were **untracked before this change**, so `git add` staged them as brand
   new files (492 insertions total) rather than showing a small diff. The line-level changes
   inside each file are exactly as specified in the brief (verified via Read before/after); the
   large insert count is purely an artifact of these files not having been committed previously,
   not evidence of extra edits.
2. Commit landed on the current branch `docs/output-slack-spec` (not `master`/`main`) since that
   was the checked-out branch at the time — no branch switch was performed, per instructions not
   to do anything beyond the specified edits.
3. CRLF-vs-LF warnings appeared during `git add` (Windows line-ending normalization) — informational
   only, no action needed.
