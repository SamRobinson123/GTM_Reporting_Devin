"""
Read-only validator for output/data/risk/risk_judgments.json against
output/data/risk/risk_candidates.json. Verifies the judging agent actually did what SKILL.md
asked: read every deal's calls once, answered all three rubrics per deal in the same pass, and
wrote evidence whose highlights actually resolve.

Run standalone: python .claude/skills/gtm-risk-report/scripts/validate_judgments.py
Exits non-zero and prints failures on error. pipeline/render_risk_report.py imports validate()
and refuses to render on hard errors when strict=True, so this check can't be skipped by
invoking the renderer directly.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'pipeline'))
from publish_report import data_path  # noqa: E402

_SEVERITIES = {'strong', 'moderate', 'weak'}
_SLIP_KINDS = {'explicit', 'implicit'}
_EVIDENCE_SOURCES = {'calls', 'notes', 'both'}
_COMPETITIVE_KINDS = {'competitor', 'build-in-house', 'both'}
_LOSS_BARS = {'committed-to-competitor', 'explicit-refusal'}
_BADGES = ('slip', 'loss', 'competitive')


class ValidationError(Exception):
    """Raised on a hard validation failure. .errors holds every message found."""
    def __init__(self, errors):
        self.errors = errors
        super().__init__(f"{len(errors)} validation error(s): " + "; ".join(errors[:5]))


def _ws_normalize(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def _resolve_highlight(context, highlight):
    """Try exact -> case-insensitive -> whitespace-tolerant. Returns tier name or None."""
    text = highlight['text']
    nth = highlight.get('nth', 1)

    def _find_nth(hay, needle, flags=0):
        pattern = re.compile(re.escape(needle), flags)
        matches = list(pattern.finditer(hay))
        return matches[nth - 1] if len(matches) >= nth else None

    if _find_nth(context, text):
        return 'exact'
    if _find_nth(context, text, re.I):
        return 'case-insensitive'
    ws_pattern = r'\s+'.join(re.escape(part) for part in text.split())
    matches = list(re.finditer(ws_pattern, context, re.I))
    if len(matches) >= nth:
        return 'whitespace-tolerant'
    return None


def load(out_root=None):
    candidates = json.loads(data_path('risk', 'risk_candidates.json', out_root=out_root).read_text())
    judgments = json.loads(data_path('risk', 'risk_judgments.json', out_root=out_root).read_text())
    return candidates, judgments


def validate(candidates=None, judgments=None, out_root=None, raise_on_error=True):
    """Returns a report dict: {'errors': [...], 'warnings': [...], 'summary': {...}}.
    Raises ValidationError if raise_on_error and errors is non-empty."""
    if candidates is None or judgments is None:
        candidates, judgments = load(out_root=out_root)

    errors, warnings = [], []
    cand_by_id = {c['opportunity_id']: c for c in candidates['candidates']}

    # 1. parses / joins / no dupes
    seen = set()
    for d in judgments['deals']:
        oid = d.get('opportunity_id')
        if oid in seen:
            errors.append(f"duplicate opportunity_id in judgments: {oid}")
        seen.add(oid)
        if oid not in cand_by_id:
            errors.append(f"judged deal not in candidates: {oid}")

    # 2. coverage
    if judgments.get('unjudged'):
        errors.append(f"unjudged is non-empty: {judgments['unjudged']}")
    if len(judgments['deals']) != len(candidates['candidates']):
        errors.append(f"judged {len(judgments['deals'])} deals but "
                      f"{len(candidates['candidates'])} candidates exist")

    exact_ct = ws_ct = unresolved_ct = 0
    triaged_with_all_rubrics = 0
    incomplete_calls_read = 0

    for d in judgments['deals']:
        oid = d.get('opportunity_id')
        cand = cand_by_id.get(oid)
        if cand is None:
            continue

        # 3. one-pass proof
        expected_calls = {c['call_time'] for c in cand.get('calls', [])}
        actual_calls = set(d.get('read_log', {}).get('calls_read', []))
        if actual_calls != expected_calls:
            incomplete_calls_read += 1
            errors.append(f"{oid}: calls_read {actual_calls} != candidate calls {expected_calls}")

        # 4. simultaneity proof
        verdicts = d.get('verdicts', {})
        if cand.get('triaged'):
            missing = [b for b in _BADGES if b not in verdicts]
            if missing:
                errors.append(f"{oid}: triaged deal missing rubric verdict(s) {missing}")
            else:
                triaged_with_all_rubrics += 1
                for badge, v in verdicts.items():
                    if not isinstance(v, dict) or 'flagged' not in v:
                        errors.append(f"{oid}: verdicts.{badge} missing 'flagged'")
                        continue
                    if v['flagged'] and not v.get('verdict'):
                        errors.append(f"{oid}: verdicts.{badge} flagged but no 'verdict' text")
                    if not v['flagged'] and not v.get('why_not'):
                        errors.append(f"{oid}: verdicts.{badge} not flagged but no 'why_not'")

        # 6. enum/consistency
        badges = set(d.get('badges', []))
        for badge in _BADGES:
            v = verdicts.get(badge, {})
            flagged = v.get('flagged', False)
            if flagged and badge not in badges:
                errors.append(f"{oid}: verdicts.{badge} flagged but '{badge}' not in badges")
            if not flagged and badge in badges:
                errors.append(f"{oid}: '{badge}' in badges but verdicts.{badge} not flagged")
            if flagged:
                sev = v.get('severity')
                if badge != 'slip' and sev not in _SEVERITIES:
                    errors.append(f"{oid}: verdicts.{badge}.severity invalid: {sev!r}")
                if badge == 'slip' and v.get('kind') not in _SLIP_KINDS:
                    errors.append(f"{oid}: verdicts.slip.kind invalid: {v.get('kind')!r}")
                if badge == 'slip' and v.get('evidence_source') not in _EVIDENCE_SOURCES:
                    errors.append(f"{oid}: verdicts.slip.evidence_source invalid: {v.get('evidence_source')!r}")
                if badge == 'competitive' and v.get('kind') not in _COMPETITIVE_KINDS:
                    errors.append(f"{oid}: verdicts.competitive.kind invalid: {v.get('kind')!r}")
                if badge == 'loss' and v.get('bar') not in _LOSS_BARS:
                    errors.append(f"{oid}: verdicts.loss.bar invalid: {v.get('bar')!r}")
                ev = [e for e in d.get('evidence', []) if e.get('badge') == badge]
                if not ev:
                    errors.append(f"{oid}: '{badge}' flagged but no evidence items")

        # 5. highlight resolvability + context substring check
        for e in d.get('evidence', []):
            context = e.get('context', '')
            for h in e.get('highlights', []):
                tier = _resolve_highlight(context, h)
                if tier is None:
                    unresolved_ct += 1
                    errors.append(f"{oid}: highlight {h['text']!r} does not resolve in its context")
                elif tier == 'exact':
                    exact_ct += 1
                else:
                    ws_ct += 1
                    warnings.append(f"{oid}: highlight {h['text']!r} resolved via {tier}")

            # context should trace back to real source text (whitespace-normalized substring)
            source_text = None
            if e.get('source') == 'call':
                call = next((c for c in cand.get('calls', []) if c['call_time'] == e.get('call_time')), None)
                source_text = call['summary'] if call else None
            else:
                source_text = (cand.get('opp_notes') or {}).get(e.get('field'))
                if source_text is None and e.get('field') == 'next_steps_history':
                    log = (cand.get('opp_notes') or {}).get('next_steps_log') or []
                    source_text = ' '.join(x['text'] for x in log)
            if source_text is not None and _ws_normalize(context) not in _ws_normalize(source_text):
                warnings.append(f"{oid}: evidence context does not appear to trace back to source text")

    # reconciliation (non-fatal): triage-hit deals that were not ultimately flagged on any rubric
    judg_by_id = {d['opportunity_id']: d for d in judgments['deals']}
    triage_not_flagged = 0
    for c in candidates['candidates']:
        if not c.get('triaged'):
            continue
        d = judg_by_id.get(c['opportunity_id'], {})
        if not any(v.get('flagged') for v in d.get('verdicts', {}).values()):
            triage_not_flagged += 1
    warnings.append(f"triage-hit deals not flagged on any rubric: {triage_not_flagged}")

    summary = {
        'judged': len(judgments['deals']), 'candidates_total': len(candidates['candidates']),
        'calls_read_complete': len(judgments['deals']) - incomplete_calls_read,
        'triaged_with_all_3_rubrics': triaged_with_all_rubrics,
        'highlights_exact': exact_ct, 'highlights_ws_fallback': ws_ct, 'highlights_unresolved': unresolved_ct,
    }

    if raise_on_error and errors:
        raise ValidationError(errors)
    return {'errors': errors, 'warnings': warnings, 'summary': summary}


def main():
    try:
        result = validate(raise_on_error=True)
    except ValidationError as e:
        for err in e.errors:
            print(f"ERROR: {err}")
        print(f"\n{len(e.errors)} error(s).")
        sys.exit(1)
    s = result['summary']
    print(f"judged {s['judged']}/{s['candidates_total']} · "
          f"calls_read complete {s['calls_read_complete']}/{s['judged']} · "
          f"triaged with all 3 rubrics {s['triaged_with_all_3_rubrics']} · "
          f"highlights exact {s['highlights_exact']}, "
          f"ws-fallback {s['highlights_ws_fallback']}, "
          f"unresolved {s['highlights_unresolved']}")
    for w in result['warnings']:
        print(f"WARNING: {w}")


if __name__ == '__main__':
    main()
