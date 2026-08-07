"""
Render the single self-contained gtm-risk-report HTML file from the agent-written judgment
artifact (output/data/risk/risk_judgments.json) joined against the deterministic candidate
pull (output/data/risk/risk_candidates.json) and the pipe-balance timepoints
(output/gtm_timepoints.json). Purely a rendering step -- it does NOT judge anything; the agent
already did that. See .claude/skills/gtm-risk-report/SKILL.md for the full workflow.

Usage: python pipeline/render_risk_report.py [--out-root DIR] [--date YYYY-MM-DD] [--no-validate]
"""
import argparse
import base64
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / '.claude' / 'skills' / 'gtm-risk-report' / 'scripts'))

from config import OUTPUT  # pipeline/ is already on sys.path for the skill scripts
from publish_report import data_path, report_paths
from validate_judgments import validate, ValidationError

ASSETS = Path(__file__).resolve().parent / 'assets'
LOGO_CANDIDATES = (ROOT / 'dashboard' / 'assets' / 'tricentis-logo.png',
                   ROOT / 'tricentis-logo.png')

NOTE_LABELS = {
    'next_step': 'NextStep', 'next_steps_history': 'Next_Steps_History__c',
    'sa_next_steps': 'SA_Next_Steps__c', 'manager_notes': 'Manager_Notes__c',
    'ae_notes': 'AE_Notes__c', 'competitive_environment_notes': 'Competitive_Environment_Notes__c',
    'description': 'Opp_Description__c', 'loss_notes': 'Loss_Notes__c',
    'technical_win_loss_comments': 'Technical_Win_Loss_Comments__c',
}

_BADGES = ('slip', 'loss', 'competitive')


def logo_data_uri(path=None):
    candidates = (path,) if path else LOGO_CANDIDATES
    for p in candidates:
        if p and Path(p).exists():
            data = base64.b64encode(Path(p).read_bytes()).decode('ascii')
            return f"data:image/png;base64,{data}"
    return None


def load_judgments(out_root=None):
    return json.loads(data_path('risk', 'risk_judgments.json', out_root=out_root).read_text())


def load_candidates(out_root=None):
    return json.loads(data_path('risk', 'risk_candidates.json', out_root=out_root).read_text())


def load_timepoints(out_root=None):
    p = (Path(out_root) if out_root else Path(OUTPUT)) / 'gtm_timepoints.json'
    if not p.exists():
        return []
    return json.loads(p.read_text())


def _resolve_highlight_span(context, highlight):
    """Ladder: exact -> case-insensitive -> whitespace-tolerant. Returns (start, end, tier) of
    the nth match, or None if unresolvable."""
    text, nth = highlight['text'], highlight.get('nth', 1)

    def _nth_span(pattern, flags=0):
        matches = list(re.finditer(pattern, context, flags))
        if len(matches) >= nth:
            m = matches[nth - 1]
            return m.start(), m.end()
        return None

    span = _nth_span(re.escape(text))
    if span:
        return (*span, 'exact')
    span = _nth_span(re.escape(text), re.I)
    if span:
        return (*span, 'case-insensitive')
    ws_pattern = r'\s+'.join(re.escape(part) for part in text.split())
    span = _nth_span(ws_pattern, re.I)
    if span:
        return (*span, 'whitespace-tolerant')
    return None


def _render_context_html(context, highlights, badge, warnings, oid):
    """Escape context then wrap each resolvable highlight in <mark class="hl-*">, working on
    escaped text with span offsets computed on the raw string (escaping is length-preserving
    for the characters we mark since real text rarely contains &/<>/quotes at match boundaries;
    we still resolve on raw text and escape each individual chunk before reassembly, which is
    correct regardless)."""
    hl_class = {'slip': 'hl-slip', 'loss': 'hl-loss', 'competitive': 'hl-comp'}[badge]
    spans = []
    for h in highlights or []:
        resolved = _resolve_highlight_span(context, h)
        if resolved is None:
            warnings.append(f"{oid}: highlight {h['text']!r} unresolved in its own context")
            continue
        start, end, tier = resolved
        if tier != 'exact':
            warnings.append(f"{oid}: highlight {h['text']!r} resolved via {tier}")
        spans.append((start, end))
    spans.sort()
    # merge overlaps defensively
    merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    out, pos = [], 0
    for s, e in merged:
        out.append(html.escape(context[pos:s]))
        out.append(f'<mark class="{hl_class}">{html.escape(context[s:e])}</mark>')
        pos = e
    out.append(html.escape(context[pos:]))
    return ''.join(out)


def build_view_model(judgments, candidates):
    warnings = []
    cand_by_id = {c['opportunity_id']: c for c in candidates['candidates']}

    deals = []
    for d in judgments['deals']:
        if not d.get('badges'):
            continue  # unflagged deals don't appear in the report, only in the KPI denominator
        cand = cand_by_id.get(d['opportunity_id'], {})
        evidence = []
        for e in d.get('evidence', []):
            e = dict(e)
            e['context_html'] = _render_context_html(
                e.get('context', ''), e.get('highlights', []), e['badge'], warnings, d['opportunity_id'])
            if e.get('source') == 'note' and e.get('field'):
                e['field_label'] = NOTE_LABELS.get(e['field'], e['field'])
            evidence.append(e)
        deals.append({
            'opportunity_id': d['opportunity_id'],
            'account_name': cand.get('account_name', '—'),
            'geo': cand.get('geo', 'Unassigned'),
            'nacv': cand.get('nacv', 0),
            'account_executive': cand.get('account_executive'),
            'stage': cand.get('stage'),
            'stage_age_days': cand.get('stage_age_days'),
            'deal_type': cand.get('deal_type'),
            'segment': cand.get('segment'),
            'close_date': cand.get('close_date'),
            'n_calls': cand.get('n_calls'),
            'badges': d['badges'],
            'verdicts': d.get('verdicts', {}),
            'evidence': evidence,
        })

    candidates_total = judgments.get('meta', {}).get('candidates_total', len(candidates['candidates']))
    nacv_total = sum(c.get('nacv', 0) for c in candidates['candidates'])
    nacv_flagged = sum(d['nacv'] for d in deals)
    by_badge = {b: sum(1 for d in deals if b in d['badges']) for b in _BADGES}
    multi_risk = sum(1 for d in deals if len(d['badges']) > 1)

    kpis = {
        'deals_flagged': len(deals), 'candidates_total': candidates_total,
        'nacv_flagged': nacv_flagged, 'nacv_total': nacv_total,
        'by_badge': by_badge, 'multi_risk': multi_risk,
    }
    return {'deals': deals, 'kpis': kpis, 'warnings': warnings, 'meta': judgments.get('meta', {})}


def render_html(view_model, timepoints, *, date, logo_uri, quarter_label):
    tpl = (ASSETS / 'risk_report.html.tpl').read_text(encoding='utf-8')
    css = (ASSETS / 'risk_report.css').read_text(encoding='utf-8')
    js = (ASSETS / 'risk_report.js').read_text(encoding='utf-8')

    payload = {'deals': view_model['deals'], 'kpis': view_model['kpis'], 'timepoints': timepoints}
    data_json = json.dumps(payload, default=str).replace('</', '<\\/')

    reconciliation = ''
    meta = view_model.get('meta', {})
    if 'triaged_total' in meta:
        reconciliation = (f"Triaged {meta['triaged_total']} of {meta.get('candidates_total', '?')} "
                          f"candidates; {view_model['kpis']['deals_flagged']} ultimately flagged.")

    logo_html = f'<img class="mast-logo" src="{logo_uri}" alt="Tricentis">' if logo_uri else ''
    freshness = meta.get('data', 'unknown')

    html_out = tpl
    html_out = html_out.replace('/*__CSS__*/', css)
    html_out = html_out.replace('/*__JS__*/', js)
    html_out = html_out.replace('<!--__DATA__-->', data_json)
    html_out = html_out.replace('<!--__LOGO__-->', logo_html)
    html_out = html_out.replace('{{DATELINE}}', date)
    html_out = html_out.replace('{{QUARTER}}', quarter_label or '')
    html_out = html_out.replace('{{DATA_FRESHNESS}}', freshness)
    html_out = html_out.replace('{{RECONCILIATION_NOTE}}', reconciliation)
    return html_out


def render_risk_report(judgments=None, candidates=None, timepoints=None, *,
                       out_root=None, date=None, strict=True):
    if judgments is None:
        judgments = load_judgments(out_root=out_root)
    if candidates is None:
        candidates = load_candidates(out_root=out_root)
    if timepoints is None:
        timepoints = load_timepoints(out_root=out_root)

    validation_warnings = []
    if strict:
        result = validate(candidates, judgments, raise_on_error=True)
        validation_warnings = result['warnings']
    else:
        try:
            result = validate(candidates, judgments, raise_on_error=False)
            validation_warnings = result['warnings'] + [f"ERROR (non-strict): {e}" for e in result['errors']]
        except Exception:
            validation_warnings = ["validation could not run"]

    view_model = build_view_model(judgments, candidates)
    view_model['warnings'] = view_model['warnings'] + validation_warnings

    date = date or datetime.now().strftime('%Y-%m-%d')
    quarter_label = judgments.get('meta', {}).get('quarter', '')
    html_out = render_html(view_model, timepoints, date=date, logo_uri=logo_data_uri(), quarter_label=quarter_label)

    latest, archive = report_paths('risk', 'risk_report', 'html', date=date, out_root=out_root)
    latest.write_text(html_out, encoding='utf-8')
    archive.write_text(html_out, encoding='utf-8')

    return {'latest': latest, 'archive': archive, 'date': date, 'warnings': view_model['warnings'],
            'view_model': view_model}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out-root', default=None)
    ap.add_argument('--date', default=None)
    ap.add_argument('--no-validate', action='store_true')
    args = ap.parse_args()
    try:
        result = render_risk_report(out_root=args.out_root, date=args.date, strict=not args.no_validate)
    except ValidationError as e:
        for err in e.errors:
            print(f"ERROR: {err}")
        sys.exit(1)
    print(f"Wrote {result['latest']}")
    print(f"Archived {result['archive']}")
    for w in result['warnings']:
        print(f"WARNING: {w}")


if __name__ == '__main__':
    main()
