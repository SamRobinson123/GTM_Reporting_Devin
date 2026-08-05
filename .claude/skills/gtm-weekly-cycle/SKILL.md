---
name: gtm-weekly-cycle
description: >-
  Run the full weekly GTM reporting cycle end-to-end: re-run the Synapse queries and the
  win-probability model, refresh the dashboard's data feeds, rebuild the combined risk report
  (slip / loss / competitive, one row per deal), and publish one self-contained HTML weekly brief
  that carries both the dashboard visuals and the risk report summary. Use this for the Monday
  reporting run, or whenever the user asks to "refresh everything", "run the weekly report",
  "update the dashboard and the reports", or wants one combined report instead of separate
  per-risk ones.
---

# GTM weekly reporting cycle

The Monday run. Three deterministic stages with one judgment stage in the middle:

```
python pipeline/weekly.py prep      # queries, model, dashboard JSON, candidate set
  -> gtm-risk-report                # agent judgment: slip + loss + competitive in one pass
python pipeline/weekly.py brief     # risk report + dashboard screenshots + one weekly brief
```

To run the whole cycle unattended on a machine that already has VPN + `az login`, use
`scripts/run_weekly.sh` (macOS/Linux) or `scripts\run_weekly.ps1` (Windows): they do stage 2, drive
stages 3-4 through Claude Code, log to `output/logs/`, and carry the cron / Task Scheduler entry in
their own comments. Pass `--no-agent` / `-NoAgent` to do the deterministic stages only.

## 1. Authenticate first

Synapse needs VPN plus a live `az login`. Check with `az account show` (read-only). If it fails,
**stop and ask the user** to run `az login` — never fabricate a token and never present stale data
as fresh. If a pull fails after that, the selector falls back to its cached candidate JSON; say so
explicitly in the brief rather than passing cached data off as live.

## 2. `python pipeline/weekly.py prep`

Runs `pull` → `pull_call_summaries` → `extract_signals` → the win-probability notebook →
`coverage` → `pipe_create`, then the risk candidate selector. This refreshes both the dashboard's
`output/*.json` feeds and `output/data/risk/risk_candidates.json`.

`--skip-pull` reuses the existing `data/` pull and model (offline reruns, or a second brief on the
same day's data) — only use it when the user asks for it, and note it in the brief.

## 3. Run the risk report skill

Invoke `gtm-risk-report` and follow its judging bars — this stage is why the cycle is not a cron
job. It reads each deal's calls and notes once and classifies against all three rubrics (slip,
loss, competitive) in the same pass. Writes `output/data/risk/risk_judgments.json`, validates it,
and renders `output/reports/risk/{latest,archive}/risk_report.html`.

Do not skip the report because it comes back empty: a report with zero flagged deals is a real
result and the brief should show it as zero, not omit the section.

## 4. `python pipeline/weekly.py brief`

Reads the risk judgments from `output/data/risk/`, then:
- re-renders the single risk report (`output/reports/risk/latest/risk_report.html`) if it hasn't
  already been rendered this run,
- screenshots all five tabs of `dashboard/index.html` (served over a throwaway localhost server,
  since the dashboard's `fetch` of `output/*.json` is blocked under `file://`),
- writes `output/reports/weekly/latest/gtm_weekly_brief.html` plus a dated archive copy, with a
  KPI summary and top-risks ledger pulled straight from the judgments JSON and a link to the full
  interactive risk report.

The brief is a single self-contained file — the dashboard screenshots are inlined as data URIs, so
it can be emailed or dropped in Slack as-is with no server and no data feeds (the risk report
itself is a separate linked file, not re-embedded, since a nested interactive drawer doesn't
survive most mail clients). If Playwright or the dashboard data is missing, the capture is skipped
and the brief renders with a note in place of the visuals; fix the capture rather than shipping the
brief silently without them.

## 5. Deliver

Report to the user with: the brief's path, the risk report path, the headline counts and dollars
per badge, and anything that degraded (a failed pull, a skipped screenshot, a report that used
cached candidates). Commit the new `output/reports/**` artifacts if the user wants the run tracked
in git — `output/` is gitignored except `output/reports/`.
