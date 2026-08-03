# Task 5 report — migrate existing output/ into reports/<report>/ tree

## Status
Done. Script written exactly per brief, executed successfully, all Step 3 verifications pass, changes committed.

## Step 1 — script
Created `scripts/migrate_output.py` transcribed verbatim from the brief.

## Step 2 — run output
```
published latest at_risk/at_risk (2026-07-28) + archive + pdf
published latest competitive/competitive_risk (2026-07-30) + archive + pdf
archived slip_risk_report_2026-07-29.md -> reports/slip/archive/2026-07-29/
archived slip_risk_report_broad_2026-07-29.md -> reports/slip/archive/2026-07-29/
published latest slip/slip_broad (2026-07-31) + archive + pdf
archived slip_risk_report_strict_2026-07-29.md -> reports/slip/archive/2026-07-29/
published latest slip/slip_strict (2026-07-31) + archive + pdf
moved competitive_candidates.json -> data/competitive/
moved slip_candidates.json -> data/slip/
moved at_risk_selection.json -> data/at_risk/
Left in place: gtm_*, win_prob_odds_ratios.csv (dashboard contract).
```
Matches expected: archived/published line per report + moved line per candidate JSON.

## Step 3 — verify output (actual)
```
=== latest dirs ===
output/reports/at_risk/latest:
at_risk.md
at_risk.pdf

output/reports/competitive/latest:
competitive_risk.md
competitive_risk.pdf

output/reports/slip/latest:
slip_broad.md
slip_broad.pdf
slip_strict.md
slip_strict.pdf
=== slip archive 2026-07-29 ===
slip_broad_2026-07-29.md
slip_legacy_2026-07-29.md
slip_strict_2026-07-29.md
=== data dirs ===
output/data/at_risk:
at_risk_selection.json

output/data/competitive:
competitive_candidates.json

output/data/slip:
slip_candidates.json
=== md left in root? ===
md-left-in-root-exit=2
=== dashboard artifacts still present ===
output/gtm_coverage.json
output/gtm_intel.parquet
```
All matches the brief's expectations:
- `latest/` has `competitive_risk.md`+`.pdf`; `slip_strict.md`+`.pdf`, `slip_broad.md`+`.pdf`; `at_risk.md`+`.pdf`. ✓
- `slip/archive/2026-07-29/` has `slip_strict_2026-07-29.md`, `slip_broad_2026-07-29.md`, `slip_legacy_2026-07-29.md` (no latest for slip_legacy). ✓
- `data/<report>/` each hold their `*.json`. ✓
- No `*.md` left in `output/` root (glob failed with exit 2 → nothing matched). ✓
- `gtm_coverage.json` and `gtm_intel.parquet` still present at `output/` root. ✓

Note: `slip/archive/2026-07-31/` was also created (holding `slip_broad_2026-07-31.md/.pdf` and `slip_strict_2026-07-31.md/.pdf`) as a side effect of `publish_report` archiving the newest date alongside publishing to `latest` — consistent with the brief's description of `publish_report` writing both `latest` and `archive/<date>` for the newest file.

## Step 4 — commit
```
git add scripts/migrate_output.py output/reports
git status --porcelain | head   # confirmed nothing under output/data was staged
git commit -m "chore(output): migrate existing skill reports into reports/<report>/ tree"
```
Commit hash: `4cbfdca` (message: "chore(output): migrate existing skill reports into reports/<report>/ tree"), 20 files changed / 1383 insertions — `scripts/migrate_output.py` plus 19 files under `output/reports/` (10 archived .md, 4 `latest/*.md`+`*.pdf` pairs, plus the 2 extra archived .pdf/.md pairs for the 07-31 newest-date archive noted above).

Git note: this repo's toplevel is the user's home directory (`C:/Users/SamRobinson`), with the project as a subdirectory — pre-existing repo layout, not something this task touched. All git commands were run from the project directory and git resolved paths correctly relative to cwd.

## Concerns
None blocking. One informational note: git printed an "identity configured automatically" warning on commit (Sam Robinson <s.robinson@tricentis.com>) — cosmetic, did not affect the commit.
