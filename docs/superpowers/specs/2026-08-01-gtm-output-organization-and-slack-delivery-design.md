# GTM Output Organization & Slack Delivery — Design

## Context

The GTM skills (`gtm-competitive-risk-report`, `gtm-slip-risk-report`) all write to a single
flat `output/` folder that now mixes human-facing reports (dated markdown) with machine artifacts
(JSON, parquet, CSV). Old dated runs accumulate, filenames follow inconsistent patterns, and
there is no clear "current" report. Reports are also markdown-only, which is awkward to share with
sales leadership over Slack (not everyone reads raw `.md`).

Goal: a predictable output layout (reports vs data, per-skill, latest + archive, one naming
convention), a PDF rendering of each report, and a one-step Slack DM that delivers a summary + the
PDF to the report owner.

## Goals

- Separate human reports from machine data; group by skill; keep a stable "latest" + dated archive.
- One naming convention applied by a single shared helper (DRY) — no per-skill path logic.
- Render each report to PDF so it's shareable without markdown know-how.
- DM the owner a summary + PDF via the existing claude.ai Slack connector.

## Non-goals

- No bot-token / `slack_sdk` integration (connector-only, agent-driven).
- No changes to report *content* or the judging logic — this is packaging + delivery only.
- No auto-posting to shared channels; delivery is a private DM, run as an explicit step.

## 1. Folder structure (type-first)

```
output/
  reports/                      # tracked in git; shareable
    competitive/
      latest/   competitive_risk.md · competitive_risk.pdf        # stable names, overwritten each run
      archive/  2026-07-30/ competitive_risk_2026-07-30.md · .pdf
    slip/
      latest/   slip_strict.md/.pdf · slip_broad.md/.pdf
      archive/  2026-07-31/ slip_strict_2026-07-31.md/.pdf · slip_broad_2026-07-31.md/.pdf
  data/                         # gitignored; machine artifacts
    competitive/ competitive_candidates.json
    slip/        slip_candidates.json
    pipeline/    gtm_intel.parquet · gtm_coverage.* · gtm_timepoints.* · gtm_pipe_create.* · win_prob_odds_ratios.csv
```

Naming convention:
- **archive/`<YYYY-MM-DD>`/** → `<report>[_<variant>]_<YYYY-MM-DD>.<ext>`
- **latest/** → `<report>[_<variant>].<ext>` (no date — stable target for links/Slack)

`<report>` ∈ {`competitive_risk`, `slip`}; `<variant>` used only where a skill emits more than one
(slip → `strict`, `broad`).

## 2. Shared publisher — `pipeline/publish_report.py`

Single module both skills use, so structure/naming/PDF live in one place.

```
publish_report(report: str, markdown: str, *, variant: str|None=None, date: str|None=None) -> dict
    # writes output/reports/<report>/archive/<date>/<report>[_<variant>]_<date>.md
    #  + overwrites output/reports/<report>/latest/<report>[_<variant>].md
    #  + renders both .pdf via _md_to_pdf()
    #  returns {"md_latest","pdf_latest","md_archive","pdf_archive"}

data_path(report: str, filename: str) -> str
    # returns output/data/<report>/<filename>, mkdir-ing as needed  (report="pipeline" for shared artifacts)
```

- `date` defaults to `pipeline.config` quarter-agnostic today (`datetime.now().date()`).
- Also runnable as a CLI so the skill's report-assembly step can pipe a finished `.md` in:
  `python pipeline/publish_report.py --report slip --variant broad --md <path>`.
- Lives in `pipeline/` because the skill scripts already `sys.path.insert(0, ROOT/'pipeline')`.

## 3. Markdown → PDF (`_md_to_pdf` inside publish_report.py)

- `python-markdown` (tables ext) → minimal-CSS HTML → **Playwright Chromium** `page.pdf()`.
- Playwright is already installed (used for dashboard testing) → no new system dependency.
- Fallback: if Chromium isn't available, shell out to `npx --no-install md-to-pdf`; if that also
  fails, write the HTML next to the `.md` and note "PDF unavailable" rather than crash the run.
- One small shared CSS string (readable serif body, monospace for code, table borders).

## 4. Slack delivery (connector, agent-driven — a workflow step, not script code)

Added as **Step 5b "Deliver to Slack"** in each skill's `SKILL.md`:

1. First-ever run: call `mcp__claude_ai_Slack__authenticate`, hand the user the OAuth URL, finish
   with `complete_authentication`. Then confirm whether the connector exposes a file-upload tool.
2. Each run, after `publish_report` returns: DM the report owner (self-DM) with a **summary**
   (headline: N deals · $ exposed · per-geo counts · data freshness) and the **PDF** from `latest/`.
3. **Contingency:** if the connector is message-only (no file upload), post the summary + the PDF's
   path instead; the PDF still lives in `reports/<report>/latest/`. Decide the fallback the first
   time we connect, then record which path works in the SKILL so later runs are deterministic.
4. A DM crosses to Slack (external boundary). It's the owner's own DM and user-requested, but it is
   run as an explicit final step each time, never silently.

## 5. One-time migration

- `scripts/migrate_output.py` (or a documented one-shot): move existing `output/*.md` →
  `reports/<report>/archive/<date>/` (parse date from filename; today's date → also copy to
  `latest/`), and `output/*.json|*.parquet|*.csv` → `data/<report>|pipeline/`.
- Add to `.gitignore`: `output/data/`. Keep `output/reports/` tracked.
- Render PDFs for the current `latest/` reports so the new tree is complete.

## Files to change

- **New:** `pipeline/publish_report.py`, `scripts/migrate_output.py`.
- **Edit — JSON output paths:** `.claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py`,
  `.claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py` → write candidates via `data_path(...)`.
- **Edit — report write + Slack step:** both skills' `SKILL.md` (Step 4 write path → `publish_report`;
  new Step 5b Slack delivery).
- **Edit:** `.gitignore` (+ `output/data/`).
- **Check:** `pipeline/config.py` `OUTPUT` usage — pipeline artifacts (`gtm_intel`, `gtm_coverage`,
  `gtm_timepoints`, `gtm_pipe_create`, `win_prob_odds_ratios`) redirect to `data/pipeline/`.

## Verification

1. `python pipeline/publish_report.py --report slip --variant broad --md <an existing report>` →
   confirm `reports/slip/latest/slip_broad.md` + `.pdf` and `archive/<date>/…` exist and the PDF opens.
2. Run `select_slip_candidates.py` → confirm JSON lands in `output/data/slip/slip_candidates.json`.
3. Run the slip skill end-to-end → both reports land in the new tree with PDFs; `git status` shows
   new files only under `reports/` (data/ ignored).
4. Slack: authenticate the connector once; DM self a summary + `slip_broad.pdf`; confirm the PDF
   arrives (or the message-only fallback fires and posts the path).
5. `migrate_output.py` on the current flat `output/` → everything relocated, nothing lost, PDFs
   rendered for `latest/`.
