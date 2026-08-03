#!/usr/bin/env bash
# Weekly GTM reporting cycle, run locally (macOS/Linux) where the VPN and `az login` already work.
# Logs to output/logs/weekly-<date>.log. Schedule it with cron/launchd -- see docs at the bottom.
#
#   scripts/run_weekly.sh              # prep -> the three risk skills (via Claude Code) -> brief
#   scripts/run_weekly.sh --no-agent   # prep only; run the three skills and the brief yourself
set -uo pipefail

cd "$(dirname "$0")/.."
mkdir -p output/logs
LOG="output/logs/weekly-$(date +%F).log"
exec > >(tee -a "$LOG") 2>&1
echo "=== weekly run $(date) ==="

PY=.venv/bin/python
[ -x "$PY" ] || { python3 -m venv .venv && .venv/bin/pip install -r requirements.txt; }

# Interactive only when the cached login is gone: a scheduled run with a live token never prompts.
if ! az account show >/dev/null 2>&1; then
  echo "Azure login required."
  az login --use-device-code || { echo "ABORT: not authenticated; nothing was run."; exit 1; }
fi

$PY pipeline/weekly.py prep || { echo "ABORT: prep failed; not publishing a brief off stale data."; exit 1; }

AGENT_PROMPT='Run the gtm-weekly-cycle skill for this repo, starting at step 3: pipeline/weekly.py prep
has ALREADY run successfully, so do not re-run it. Run gtm-slip-risk-report, gtm-loss-risk-report and
gtm-competitive-risk-report (publishing empty reports as zero, never skipping one), then run
`python pipeline/weekly.py brief`. Finish by printing the brief path and each report headline.'

if [ "${1:-}" = "--no-agent" ]; then
  echo "Skipping the judgment stage (--no-agent). Run the three gtm-*-risk-report skills, then:"
  echo "  $PY pipeline/weekly.py brief"
  exit 0
elif command -v claude >/dev/null 2>&1; then
  claude -p "$AGENT_PROMPT" || {
    echo "ABORT: the risk-report stage failed; any existing brief is from an earlier run."
    exit 1
  }
else
  echo "Claude Code ('claude') not found -- the three risk reports need an agent to judge the calls."
  echo "Run them yourself, then: $PY pipeline/weekly.py brief"
  exit 1
fi

echo "Brief: output/reports/weekly/latest/gtm_weekly_brief.html"

# Schedule (Mondays 06:00 local):
#   cron:    0 6 * * 1  /full/path/to/repo/scripts/run_weekly.sh
#   launchd: a StartCalendarInterval plist with Weekday=1, Hour=6 calling this script.
