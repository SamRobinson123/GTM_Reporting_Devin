# Task 3 brief — redirect candidate JSON to output/data/<report>/

Python GTM repo on **Windows**. Two skill scripts currently write their candidate JSON to the flat
`output/` folder. Point them at the new `data_path(...)` helper (from Task 1) so they write to
`output/data/<report>/` instead.

## Global constraints
- Windows; pathlib.
- Simple Python, minimal lines. Change ONLY what's specified — do not refactor the scripts.
- `data_path(report, filename, out_root=None)` already exists in `pipeline/publish_report.py` and returns `<OUTPUT>/data/<report>/<filename>` (creating dirs). Both scripts already do `sys.path.insert(0, str(ROOT / 'pipeline'))` (or import from `config`), so `from publish_report import data_path` resolves.

## Files
- Modify: `.claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py`
- Modify: `.claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py`

## Changes

### Competitive script
Current (around line 27):
```python
OUT = Path(OUTPUT) / 'competitive_candidates.json'
```
Replace with:
```python
from publish_report import data_path
OUT = data_path('competitive', 'competitive_candidates.json')
```
Also update the module docstring's "Output:" line (near line 15) to say `output/data/competitive/competitive_candidates.json`.

### Slip script
Current (around line 41):
```python
OUT = Path(OUTPUT) / 'slip_candidates.json'
```
Replace with:
```python
from publish_report import data_path
OUT = data_path('slip', 'slip_candidates.json')
```
Also update the module docstring's "Output:" line (near line 25) to `output/data/slip/slip_candidates.json`.

IMPORTANT: place the `from publish_report import data_path` import AFTER the existing `sys.path.insert(0, ... 'pipeline')` line and after `from config import ...` — the sys.path insert must already have run so `publish_report` is importable. If the existing import block imports `OUTPUT` from config and it's now unused, you may leave it (harmless) — do not chase unrelated cleanup.

## Verify (no DB pull needed)
Run:
```bash
python -c "import sys; sys.path.insert(0,'pipeline'); from publish_report import data_path; print(data_path('slip','slip_candidates.json'))"
```
Expected: prints a path ending `output\data\slip\slip_candidates.json` and that folder now exists.
Also compile-check both edited scripts:
```bash
python -m py_compile ".claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py" ".claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py"
```
Expected: no output (compiles).

## Commit
```bash
git add ".claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py" ".claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py"
git commit -m "refactor(skills): write candidate JSON under output/data/<report>/"
```

## Report contract
Write full report to `.superpowers/sdd/2026-08-01-gtm-output-organization-and-slack-delivery/task-3-report.md`. Return ONLY: status, commit hash, one-line verify summary, concerns.
