---
name: gtm-weekly-cycle
description: >-
  Run the full weekly GTM reporting cycle end-to-end: re-run the Synapse queries and the
  win-probability model, refresh the dashboard's data feeds, rebuild the slip / loss / competitive
  risk reports, and publish one self-contained HTML weekly brief that carries both the dashboard
  visuals and all three reports. Use this for the Monday reporting run, or whenever the user asks
  to "refresh everything", "run the weekly report", "update the dashboard and the reports", or
  wants one combined report instead of the separate per-risk ones.
---

# GTM weekly reporting cycle

The Monday run. Three deterministic stages with one judgment stage in the middle:

```
python pipeline/weekly.py prep      # queries, model, dashboard JSON, candidate sets
  -> gtm-slip-risk-report, gtm-loss-risk-report, gtm-competitive-risk-report   (agent judgment)
python pipeline/weekly.py brief     # dashboard pages + screenshots + one weekly brief
```

To run the whole cycle unattended on a machine that already has VPN + `az login`, use
`scripts/run_weekly.sh` (macOS/Linux) or `scripts\run_weekly.ps1` (Windows): they do stage 2, drive
stages 3-4 through Claude Code, log to `output/logs/`, and carry the cron / Task Scheduler entry in
their own comments. Pass `--no-agent` / `-NoAgent` to do the deterministic stages only.

## 1. Authenticate first

Synapse needs VPN plus a live `az login`. Check with `az account show` (read-only). If it fails,
**stop and ask the user** to run `az login` — never fabricate a token and never present stale data
as fresh. If a pull fails after that, the selectors fall back to their cached candidate JSON; say so
explicitly in the brief rather than passing cached data off as live.

## 2. `python pipeline/weekly.py prep`

Runs `pull` → `pull_call_summaries` → `extract_signals` → the win-probability notebook →
`coverage` → `pipe_create`, then the three candidate selectors. This refreshes both the dashboard's
`output/*.json` feeds and `output/data/{slip,loss,competitive}/*_candidates.json`.

`--skip-pull` reuses the existing `data/` pull and model (offline reruns, or a second brief on the
same day's data) — only use it when the user asks for it, and note it in the brief.

## 3. Run the three risk skills

Invoke `gtm-slip-risk-report`, `gtm-loss-risk-report`, and `gtm-competitive-risk-report`, in that
order, and follow each skill's own judging bar — this stage is why the cycle is not a cron job. They
share one candidate pull, so running them back to back in a single session avoids repeat DB
round-trips. Each publishes markdown + PDF into `output/reports/<report>/{latest,archive}/`.

Do not skip a report because it came back empty: an empty report is a real result and the brief
should show it as zero, not omit the section.

## 4. `python pipeline/weekly.py brief`

Reads whichever reports exist in `output/reports/*/latest/`, then:
- re-renders the click-through dashboard pages (`output/reports/dashboard/*.html`),
- screenshots all five tabs of `dashboard/index.html` (served over a throwaway localhost server,
  since the dashboard's `fetch` of `output/*.json` is blocked under `file://`),
- writes `output/reports/weekly/latest/gtm_weekly_brief.html` plus a dated archive copy.

The brief is a single self-contained file — the dashboard screenshots are inlined as data URIs, so
it can be emailed or dropped in Slack as-is with no server and no data feeds. If Playwright or the
dashboard data is missing, the capture is skipped and the brief renders with a note in place of the
visuals; fix the capture rather than shipping the brief silently without them.

## 5. Deliver

Report to the user with: the brief's path, the per-report headline counts and dollars, and anything
that degraded (a failed pull, a skipped screenshot, a report that used cached candidates). Commit
the new `output/reports/**` artifacts if the user wants the run tracked in git — `output/` is
gitignored except `output/reports/`.
