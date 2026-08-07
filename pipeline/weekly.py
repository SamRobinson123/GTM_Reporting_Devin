"""Monday reporting cycle, in two stages around the judgment step.

  python pipeline/weekly.py prep    # queries + model + dashboard JSON + candidate set
  <agent runs gtm-risk-report>
  python pipeline/weekly.py brief   # risk report + dashboard screenshots + one weekly brief

`prep` and `brief` are deterministic; the middle stage needs an agent because gtm-risk-report reads
call transcripts and judges them. See .claude/skills/gtm-weekly-cycle/SKILL.md for the full loop.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK = 'notebooks/win_probability.ipynb'
SELECTORS = [
    '.claude/skills/gtm-risk-report/scripts/select_risk_candidates.py',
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
    print('prep done. Now run the gtm-risk-report skill, then: python pipeline/weekly.py brief')


def brief():
    """Everything downstream of the skill's judgment artifact: the single risk report, dashboard
    screenshots, and the self-contained weekly brief."""
    from render_risk_report import render_risk_report
    from render_vault import emit_vault
    from capture_dashboard import capture_dashboard
    from weekly_brief import load_reports, render_weekly_brief

    try:
        rr_result = _step('Render risk report', render_risk_report)
    except FileNotFoundError:
        sys.exit('No risk judgments in output/data/risk/ — run the gtm-risk-report skill first.')

    def _vault():
        try:
            return emit_vault(rr_result['view_model'], date=rr_result['date'])
        except Exception as e:
            print(f'Vault emit failed: {e}')
    _step('Emit vault notes', _vault)
    reports = _step('Load risk report', load_reports)
    if not reports:
        sys.exit('No risk judgments in output/data/risk/ — run the gtm-risk-report skill first.')
    print(f'Loaded: {", ".join(sorted(reports))}')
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
