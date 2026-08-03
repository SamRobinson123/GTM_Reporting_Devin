# Task 5 brief — one-time migration of existing output/ into the new tree

Python GTM repo on **Windows**, Git Bash. Move the existing flat report/candidate files into the
new structure (Tasks 1–2 built the helper). **This brief's code supersedes the plan's version** —
the plan's loop overwrote `latest/` with older dates; the version below groups by stem, archives
older dates, and publishes only the newest as `latest`.

## Global constraints
- Windows; pathlib. Simple Python.
- **Do NOT move the pipeline/dashboard artifacts:** `gtm_coverage.*`, `gtm_intel.*`, `gtm_pipe_create.*`, `gtm_timepoints.*`, `win_prob_odds_ratios.csv` stay at `output/` root (the dashboard reads them there). Only the files named in MAP/CAND below move.
- `publish_report(report, stem, markdown_text, *, date=None, out_root=None, pdf=True)` (from `pipeline/publish_report.py`) writes BOTH `reports/<report>/latest/<stem>.md` AND `reports/<report>/archive/<date>/<stem>_<date>.md`, plus PDFs. So call it ONLY for the newest date of each stem; write older dates to archive directly (no `latest` overwrite).

## Files
- Create: `scripts/migrate_output.py`

## Current files this migrates (verified present now)
Reports: `at_risk_report_2026-07-28.md`, `competitive_risk_report_2026-07-30.md`,
`slip_risk_report_2026-07-29.md` (legacy pre-split combined), `slip_risk_report_broad_2026-07-29.md`,
`slip_risk_report_broad_2026-07-31.md`, `slip_risk_report_strict_2026-07-29.md`,
`slip_risk_report_strict_2026-07-31.md`.
Candidate JSON: `at_risk_selection.json`, `competitive_candidates.json`, `slip_candidates.json`.

## Step 1 — write `scripts/migrate_output.py` exactly
```python
"""One-shot migration of existing flat output/ files into the reports/<report>/{latest,archive}
and data/<report>/ tree. Idempotent: re-running after files are moved is a no-op. Leaves the
dashboard's flat pipeline artifacts (gtm_*, win_prob_odds_ratios.csv) untouched."""
import re, shutil, sys
from pathlib import Path
from collections import defaultdict
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from publish_report import publish_report
OUT = ROOT / "output"

MAP = [   # (fullmatch regex on filename) -> (report_dir, stem);  legacy combined pattern kept LAST
    (re.compile(r"competitive_risk_report_(\d{4}-\d{2}-\d{2})\.md"), ("competitive", "competitive_risk")),
    (re.compile(r"slip_risk_report_strict_(\d{4}-\d{2}-\d{2})\.md"), ("slip", "slip_strict")),
    (re.compile(r"slip_risk_report_broad_(\d{4}-\d{2}-\d{2})\.md"),  ("slip", "slip_broad")),
    (re.compile(r"at_risk_report_(\d{4}-\d{2}-\d{2})\.md"),          ("at_risk", "at_risk")),
    (re.compile(r"slip_risk_report_(\d{4}-\d{2}-\d{2})\.md"),        ("slip", "slip_legacy")),
]
ARCHIVE_ONLY = {"slip_legacy"}   # pre-split combined report: preserve in archive, never latest
CAND = {"competitive_candidates.json": "competitive", "slip_candidates.json": "slip",
        "at_risk_selection.json": "at_risk"}

def classify(name):
    for rx, (rep, stem) in MAP:
        m = rx.fullmatch(name)
        if m:
            return rep, stem, m.group(1)
    return None

def archive_only(rep, stem, date, src):
    dst = OUT / "reports" / rep / "archive" / date
    dst.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst / f"{stem}_{date}.md"))
    print(f"archived {src.name} -> reports/{rep}/archive/{date}/")

def main():
    groups = defaultdict(list)              # (rep,stem) -> [(date, path)]
    for f in OUT.glob("*.md"):
        c = classify(f.name)
        if c:
            groups[(c[0], c[1])].append((c[2], f))
    for (rep, stem), items in groups.items():
        items.sort()                        # by date asc; newest last
        if stem in ARCHIVE_ONLY:
            for date, f in items:
                archive_only(rep, stem, date, f)
            continue
        for date, f in items[:-1]:          # older dates -> archive only
            archive_only(rep, stem, date, f)
        date, f = items[-1]                 # newest -> latest + archive + PDF
        publish_report(rep, stem, f.read_text(encoding="utf-8"), date=date)
        f.unlink()
        print(f"published latest {rep}/{stem} ({date}) + archive + pdf")
    for name, rep in CAND.items():
        src = OUT / name
        if src.exists():
            dst = OUT / "data" / rep / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            print(f"moved {name} -> data/{rep}/")
    print("Left in place: gtm_*, win_prob_odds_ratios.csv (dashboard contract).")

if __name__ == "__main__":
    main()
```

## Step 2 — run it
`python scripts/migrate_output.py`
Expected prints: archived/published lines for each report, moved lines for the 3 candidate JSONs.

## Step 3 — verify the new tree
```bash
ls output/reports/competitive/latest output/reports/slip/latest output/reports/at_risk/latest
ls output/reports/slip/archive/2026-07-29
ls output/data/competitive output/data/slip output/data/at_risk
ls output/*.md 2>/dev/null; echo "md-left-in-root-exit=$?"
ls output/gtm_coverage.json output/gtm_intel.parquet
```
Expected:
- `latest/` has `competitive_risk.md`+`.pdf`; `slip_strict.md`+`.pdf`, `slip_broad.md`+`.pdf`; `at_risk.md`+`.pdf`.
- `slip/archive/2026-07-29/` has `slip_strict_2026-07-29.md`, `slip_broad_2026-07-29.md`, `slip_legacy_2026-07-29.md` (no latest for slip_legacy).
- `data/<report>/` each hold their `*.json`.
- No `*.md` left in `output/` root.
- `gtm_coverage.json` and `gtm_intel.parquet` STILL present at `output/` root.

## Step 4 — commit (reports tracked; data ignored)
```bash
git add scripts/migrate_output.py output/reports
git status --porcelain | head          # confirm nothing under output/data is staged
git commit -m "chore(output): migrate existing skill reports into reports/<report>/ tree"
```

## Report contract
Write full report to `.superpowers/sdd/2026-08-01-gtm-output-organization-and-slack-delivery/task-5-report.md` (include the Step 3 verify output). Return ONLY: status, commit hash, one-line verify summary, concerns.
