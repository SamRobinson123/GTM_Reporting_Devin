<#
Weekly GTM reporting cycle, run locally on Windows where the VPN and `az login` already work.
Logs to output\logs\weekly-<date>.log. Schedule it with Task Scheduler -- see the bottom of this file.

  .\scripts\run_weekly.ps1             # prep -> the three risk skills (via Claude Code) -> brief
  .\scripts\run_weekly.ps1 -NoAgent    # prep only; run the three skills and the brief yourself
#>
param([switch]$NoAgent)

Set-Location (Join-Path $PSScriptRoot '..')
New-Item -ItemType Directory -Force -Path output\logs | Out-Null
$log = "output\logs\weekly-$(Get-Date -Format yyyy-MM-dd).log"
Start-Transcript -Path $log -Append | Out-Null
Write-Host "=== weekly run $(Get-Date) ==="

$py = '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) {
  python -m venv .venv
  .venv\Scripts\pip.exe install -r requirements.txt
}

# Interactive only when the cached login is gone: a scheduled run with a live token never prompts.
az account show 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Azure login required.'
  az login --use-device-code
  if ($LASTEXITCODE -ne 0) { Write-Host 'ABORT: not authenticated; nothing was run.'; Stop-Transcript; exit 1 }
}

& $py pipeline\weekly.py prep
if ($LASTEXITCODE -ne 0) { Write-Host 'ABORT: prep failed; not publishing a brief off stale data.'; Stop-Transcript; exit 1 }

$prompt = @'
Run the gtm-weekly-cycle skill for this repo, starting at step 3: pipeline/weekly.py prep has ALREADY
run successfully, so do not re-run it. Run gtm-slip-risk-report, gtm-loss-risk-report and
gtm-competitive-risk-report (publishing empty reports as zero, never skipping one), then run
`python pipeline/weekly.py brief`. Finish by printing the brief path and each report headline.
'@

if ($NoAgent) {
  Write-Host 'Skipping the judgment stage (-NoAgent). Run the three gtm-*-risk-report skills, then:'
  Write-Host "  $py pipeline\weekly.py brief"
  Stop-Transcript; exit 0
} elseif (Get-Command claude -ErrorAction SilentlyContinue) {
  claude -p $prompt
  if ($LASTEXITCODE -ne 0) {
    Write-Host 'ABORT: the risk-report stage failed; any existing brief is from an earlier run.'
    Stop-Transcript; exit 1
  }
} else {
  Write-Host 'Claude Code (claude) not found -- the three risk reports need an agent to judge the calls.'
  Write-Host "Run them yourself, then: $py pipeline\weekly.py brief"
  Stop-Transcript; exit 1
}

Write-Host 'Brief: output\reports\weekly\latest\gtm_weekly_brief.html'
Stop-Transcript

# Schedule (Mondays 06:00 local), from an elevated PowerShell in the repo root:
#   $a = New-ScheduledTaskAction -Execute 'powershell.exe' `
#          -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$PWD\scripts\run_weekly.ps1`""
#   $t = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 6am
#   Register-ScheduledTask -TaskName 'GTM weekly brief' -Action $a -Trigger $t -RunLevel Highest
