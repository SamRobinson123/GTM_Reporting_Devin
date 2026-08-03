"""Monday reporting cycle, in two stages around the judgment step.

  python pipeline/weekly.py prep    # queries + model + dashboard JSON + candidate sets
  <agent runs gtm-slip-risk-report, gtm-loss-risk-report, gtm-competitive-risk-report>
  python pipeline/weekly.py brief   # dashboard screenshots + per-report HTML + one weekly brief

`prep` and `brief` are deterministic; the middle stage needs an agent because the three skills read
call transcripts and judge them. See .claude/skills/gtm-weekly-cycle/SKILL.md for the full loop.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK = 'notebooks/win_probability.ipynb'
SELECTORS = [
    '.claude/skills/gtm-slip-risk-report/scripts/select_slip_candidates.py',
    '.claude/skills/gtm-loss-risk-report/scripts/select_loss_candidates.py',
    '.claude/skills/gtm-competitive-risk-report/scripts/select_competitive_candidates.py',
]


def _step(label, fn):
    print(f'--- {label} ---', flush=True)
    return fn()


def _run(*cmd):
    subprocess.run(cmd, check=True, cwd=ROOT)


def prep(skip_pull=False):
    """Refresh every deterministic input: SQL pulls, call signals, the win-probability model, the
    dashboard's JSON feeds, and the shared candidate sets the three risk skills read."""
    from pull import pull
    from pull_call_summaries import pull_call_summaries
    from extract_signals import extract_signals
    from coverage import coverage
    from pipe_create import pipe_create

    if not skip_pull:
        _step('Step 1: pull', pull)
        _step('Step 2: call summaries', pull_call_summaries)
        _step('Step 3: call signals', extract_signals)
        _step('Step 4: model', lambda: _run('jupyter', 'nbconvert', '--to', 'notebook',
                                            '--execute', '--inplace', NOTEBOOK))
    _step('Step 5: coverage', coverage)
    _step('Step 6: pipe create', pipe_create)
    for script in SELECTORS:
        _step(f'Candidates: {Path(script).stem}', lambda s=script: _run(sys.executable, s))
    print('prep done. Now run the three gtm-*-risk-report skills, then: python pipeline/weekly.py brief')


def brief():
    """Everything downstream of the skills' markdown: the multi-page dashboard pages, dashboard
    screenshots, and the single self-contained weekly brief."""
    from render_dashboard import render_dashboard
    from capture_dashboard import capture_dashboard
    from weekly_brief import load_reports, render_weekly_brief

    reports = _step('Load risk reports', load_reports)
    if not reports:
        sys.exit('No reports in output/reports/*/latest/ — run the three gtm-*-risk-report skills first.')
    print(f'Loaded: {", ".join(sorted(reports))}')
    _step('Render dashboard report pages', lambda: render_dashboard(reports))
    shots = _step('Capture dashboard screenshots', capture_dashboard)
    written = _step('Render weekly brief', lambda: render_weekly_brief(reports, shots))
    print(f'Weekly brief: {written["latest"]}\nArchived: {written["archive"]}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage', choices=['prep', 'brief'])
    ap.add_argument('--skip-pull', action='store_true',
                    help='prep only: reuse the existing data/ pull and model instead of re-querying Synapse')
    args = ap.parse_args()
    prep(skip_pull=args.skip_pull) if args.stage == 'prep' else brief()
